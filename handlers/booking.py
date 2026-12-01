"""Онлайн-запись: услуга → мастер → день → время → телефон → подтверждение. Плюс «Мои записи» и отмена.
Все шаги меняются в одном сообщении: анимация + подпись + кнопки."""
import re
from datetime import date, datetime, timedelta
from html import escape

from aiogram import Bot, F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder

import db
import keyboards as kbd
import knowledge as kb
import media
import sheets
import slots
from common import admin_booking_text, booking_line, notify_admins

router = Router()


class Booking(StatesGroup):
    phone = State()


# ---------- кнопки шагов ----------
def services_markup():
    b = InlineKeyboardBuilder()
    for s in kb.SERVICES.values():
        b.button(text=f"{s.name} · {kb.fmt_price(s.price).replace(' сум', '')}", callback_data=f"svc:{s.id}")
    b.adjust(1)
    return b.as_markup()


def masters_markup():
    b = InlineKeyboardBuilder()
    b.button(text="⚡ Любой свободный — быстрее всего", callback_data="mst:any")
    for mid, m in kb.MASTERS.items():
        b.button(text=f"✂️ {m['name']}", callback_data=f"mst:{mid}")
    b.button(text="‹ Назад к услугам", callback_data="bk:svc")
    b.adjust(1, 3, 1)
    return b.as_markup()


def _masters(master: str) -> list[str]:
    return list(kb.MASTERS) if master == "any" else [master]


def _rows(n: int, per_row: int) -> list[int]:
    return [per_row] * (n // per_row) + ([n % per_row] if n % per_row else [])


def days_markup(service_id: str, master: str):
    b = InlineKeyboardBuilder()
    count = 0
    today = kb.now().date()
    for d in slots.booking_days():
        n = len(slots.free_slots(service_id, _masters(master), d))
        if n:
            label = "Сегодня" if d == today else "Завтра" if d == today + timedelta(days=1) else f"{kb.WEEKDAYS[d.weekday()]} {d:%d.%m}"
            b.button(text=label, callback_data=f"day:{d.isoformat()}")
            count += 1
    b.button(text="‹ Назад к мастерам", callback_data="bk:mst")
    b.adjust(*_rows(count, 3), 1)
    return b.as_markup(), count


def times_markup(service_id: str, master: str, day: date):
    b = InlineKeyboardBuilder()
    free = slots.free_slots(service_id, _masters(master), day)
    for t, mid in free:
        b.button(text=t.strftime("%H:%M"), callback_data=f"tm:{t:%H%M}:{mid}")
    b.button(text="‹ Другой день", callback_data="bk:day")
    b.adjust(*_rows(len(free), 4), 1)
    return b.as_markup(), len(free)


def confirm_markup():
    b = InlineKeyboardBuilder()
    b.button(text="✅ Всё верно, записаться", callback_data="cf:yes")
    b.button(text="✏️ Изменить время", callback_data="bk:time")
    b.button(text="✖️ Отмена", callback_data="cf:no")
    b.adjust(1, 2)
    return b.as_markup()


# ---------- тексты шагов ----------
SERVICES_CAPTION = (
    "<b>Запись в Brass</b> · шаг 1 из 4\n\n"
    "Выберите услугу. Цены в сумах, мытьё головы и укладка уже включены ✨"
)


def _masters_caption(service_id: str) -> str:
    s = kb.SERVICES[service_id]
    lines = [f"<b>{s.name}</b> · {kb.fmt_price(s.price)} · {s.duration} мин", "<i>шаг 2 из 4</i>\n", "Кто вас подстрижёт?\n"]
    for m in kb.MASTERS.values():
        lines.append(f"<b>{m['name']}</b> — {m['about']}")
    return "\n".join(lines)


def _summary(data: dict) -> str:
    s = kb.SERVICES[data["service"]]
    start = datetime.strptime(data["start"], kb.DT_FMT)
    m = kb.MASTERS[data["master_resolved"]]["name"]
    return (
        f"💈 <b>{s.name}</b>\n"
        f"✂️ Мастер <b>{m}</b>\n"
        f"🗓 <b>{kb.WEEKDAYS_FULL[start.weekday()].capitalize()}, {start:%d.%m}</b> в <b>{start:%H:%M}</b>\n"
        f"⏱ {s.duration} мин · 💵 {kb.fmt_price(s.price)}"
    )


# ---------- шаги ----------
async def start_booking(message: Message, state: FSMContext) -> None:
    """Сразу показываем услуги — без лишних сообщений."""
    await state.clear()
    await media.send(message, "services", SERVICES_CAPTION, services_markup())


@router.callback_query(F.data == "book:start")
async def cb_book_start(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    await state.clear()
    await media.send(cb.message, "services", SERVICES_CAPTION, services_markup())


@router.callback_query(F.data.startswith("svc:"))
async def cb_service(cb: CallbackQuery, state: FSMContext):
    service_id = cb.data.split(":", 1)[1]
    if service_id not in kb.SERVICES:
        return await cb.answer("Услуга не найдена", show_alert=True)
    await state.update_data(service=service_id)
    await cb.answer()
    await media.show(cb.message, "masters", _masters_caption(service_id), masters_markup())


@router.callback_query(F.data.startswith("mst:"))
async def cb_master(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if "service" not in data:
        return await _expired(cb, state)
    master = cb.data.split(":", 1)[1]
    await state.update_data(master=master)
    await cb.answer()
    markup, count = days_markup(data["service"], master)
    who = "любой свободный мастер" if master == "any" else f"мастер {kb.MASTERS[master]['name']}"
    text = (
        f"<b>Когда вам удобно?</b> · шаг 3 из 4\n\nПоказываю только дни, где есть свободные окна. Выбран: {who}."
        if count else "На ближайшую неделю у этого мастера всё занято 😔\nВыберите другого мастера — или «любого свободного»."
    )
    await media.show(cb.message, "time", text, markup)


@router.callback_query(F.data.startswith("day:"))
async def cb_day(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if "master" not in data:
        return await _expired(cb, state)
    day = date.fromisoformat(cb.data.split(":", 1)[1])
    await state.update_data(day=day.isoformat())
    await cb.answer()
    await _show_times(cb.message, data["service"], data["master"], day)


async def _show_times(message: Message, service_id: str, master: str, day: date):
    markup, count = times_markup(service_id, master, day)
    text = (
        f"<b>{kb.WEEKDAYS_FULL[day.weekday()].capitalize()}, {day:%d.%m}</b> · шаг 4 из 4\n\nВыберите удобное время 🕰"
        if count else "Это время уже разобрали. Выберите другой день 👇"
    )
    await media.show(message, "time", text, markup)


@router.callback_query(F.data.startswith("tm:"))
async def cb_time(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    if "day" not in data:
        return await _expired(cb, state)
    _, hhmm, master_id = cb.data.split(":")
    start = datetime.strptime(f"{data['day']} {hhmm[:2]}:{hhmm[2:]}", kb.DT_FMT)
    await state.update_data(start=start.strftime(kb.DT_FMT), master_resolved=master_id)
    data = await state.get_data()
    await cb.answer()

    user = db.get_user(cb.from_user.id)
    if user and user["phone"]:
        await media.show(cb.message, "confirm", "<b>Проверим?</b>\n\n" + _summary(data), confirm_markup())
    else:
        await media.show(cb.message, "confirm", "<b>Почти готово!</b>\n\n" + _summary(data))
        await state.set_state(Booking.phone)
        await cb.message.answer(
            "📱 Последний штрих — номер телефона, чтобы мастер мог связаться с вами.\n"
            "Нажмите кнопку внизу или напишите номер.",
            reply_markup=kbd.phone_kb(),
        )


@router.callback_query(F.data.startswith("bk:"))
async def cb_back(cb: CallbackQuery, state: FSMContext):
    step = cb.data.split(":", 1)[1]
    data = await state.get_data()
    await cb.answer()
    if step == "svc" or "service" not in data:
        await media.show(cb.message, "services", SERVICES_CAPTION, services_markup())
    elif step == "mst" or "master" not in data:
        await media.show(cb.message, "masters", _masters_caption(data["service"]), masters_markup())
    elif step == "time" and "day" in data:
        await _show_times(cb.message, data["service"], data["master"], date.fromisoformat(data["day"]))
    else:
        markup, _ = days_markup(data["service"], data["master"])
        await media.show(cb.message, "time", "<b>Когда вам удобно?</b> · шаг 3 из 4", markup)


@router.message(Booking.phone, F.text == kbd.BTN_CANCEL)
async def phone_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Запись отменена. Если что — я здесь 🙂", reply_markup=kbd.main_menu())


@router.message(Booking.phone, F.contact | F.text)
async def got_phone(message: Message, state: FSMContext):
    raw = message.contact.phone_number if message.contact else message.text
    digits = re.sub(r"\D", "", raw or "")
    if len(digits) == 9:  # 90 123 45 67 → +998...
        digits = "998" + digits
    if not 11 <= len(digits) <= 15:
        return await message.answer("Не похоже на номер 🤔 Напишите в формате +998 90 123 45 67 или нажмите кнопку.")
    db.set_user_contact(message.from_user.id, message.from_user.full_name, "+" + digits)
    await state.set_state(None)  # данные записи сохраняются до подтверждения
    data = await state.get_data()
    await message.answer("Спасибо, номер сохранил 👍", reply_markup=kbd.main_menu())
    await media.send(message, "confirm", "<b>Проверим?</b>\n\n" + _summary(data), confirm_markup())


@router.callback_query(F.data == "cf:no")
async def cb_confirm_no(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.answer("Запись отменена")
    await media.show(cb.message, "services", "Окей, не записываю. Захотите — выберите услугу, это 30 секунд 🙂", services_markup())


@router.callback_query(F.data == "cf:yes")
async def cb_confirm_yes(cb: CallbackQuery, state: FSMContext, bot: Bot):
    data = await state.get_data()
    user = db.get_user(cb.from_user.id)
    if "start" not in data or not user or not user["phone"]:
        return await _expired(cb, state)

    s = kb.SERVICES[data["service"]]
    start = datetime.strptime(data["start"], kb.DT_FMT)
    end = start + timedelta(minutes=s.duration)
    start_s, end_s = start.strftime(kb.DT_FMT), end.strftime(kb.DT_FMT)
    master_id = data["master_resolved"]

    if start < kb.now() or not db.is_free(master_id, start_s, end_s):
        await cb.answer("Это время только что заняли 😔", show_alert=True)
        return await _show_times(cb.message, data["service"], data["master"], start.date())

    visit_no = db.user_visits_count(user["phone"]) + 1
    bid = db.add_booking(cb.from_user.id, user["name"], user["phone"], s.id, master_id, start_s, end_s, kb.now().strftime(kb.DT_FMT))
    await state.clear()
    await cb.answer("Готово! Вы записаны ✅")

    bonus = "\n\n🎁 Это ваш 6-й визит — скидка 50%!" if visit_no % 6 == 0 else ""
    b = InlineKeyboardBuilder()
    b.button(text="🗺 Как добраться", url=kb.map_link())
    b.button(text="🗓 Мои записи", callback_data="my:list")
    b.adjust(2)
    await media.show(
        cb.message,
        "booked",
        f"✅ <b>Вы записаны!</b>  №{bid}\n\n{_summary(data)}\n📍 {kb.SHOP['address']}\n\n"
        f"Напомню за день и за 2 часа. Кофе уже ждёт ☕{bonus}",
        b.as_markup(),
    )

    row = db.get_booking(bid)
    await notify_admins(bot, admin_booking_text(row, "🆕 <b>Новая запись</b>"))
    await sheets.append_booking([
        bid, kb.now().strftime(kb.DT_FMT), start_s, user["name"], user["phone"], s.name,
        kb.MASTERS[master_id]["name"], s.price, "активна", "",
    ])


async def _expired(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    await cb.answer("Кнопка устарела — начнём заново")
    await media.show(cb.message, "services", SERVICES_CAPTION, services_markup())


# ---------- мои записи ----------
def _my_screen(user_id: int):
    rows = db.user_upcoming(user_id, kb.now().strftime(kb.DT_FMT))
    b = InlineKeyboardBuilder()
    if not rows:
        b.button(text="📅 Записаться", callback_data="book:start")
        text = (
            "<b>Мои записи</b>\n\n"
            "Пока здесь пусто — ни одной предстоящей записи.\n"
            "Самое время освежить стрижку ✂️ Это займёт 30 секунд."
        )
        return text, b.as_markup()
    lines = ["<b>Мои записи</b>\n"]
    for r in rows:
        lines.append(f"<b>№{r['id']}</b> · {escape(booking_line(r))}")
        b.button(text=f"✖️ Отменить №{r['id']}", callback_data=f"cancel:{r['id']}")
    b.button(text="📅 Записаться ещё", callback_data="book:start")
    b.adjust(1)
    lines.append("\n<i>Перенести = отменить и выбрать новое время.</i>")
    return "\n".join(lines), b.as_markup()


async def show_my_bookings(message: Message, user_id: int) -> None:
    text, markup = _my_screen(user_id)
    await media.send(message, "my", text, markup)


@router.callback_query(F.data == "my:list")
async def cb_my(cb: CallbackQuery):
    await cb.answer()
    text, markup = _my_screen(cb.from_user.id)
    await media.send(cb.message, "my", text, markup)


@router.callback_query(F.data.startswith("cancel:"))
async def cb_cancel(cb: CallbackQuery, bot: Bot):
    bid = int(cb.data.split(":", 1)[1])
    b = db.get_booking(bid)
    if not b or b["user_id"] != cb.from_user.id:
        return await cb.answer("Запись не найдена", show_alert=True)
    if b["status"] != "active":
        return await cb.answer("Эта запись уже отменена или завершена", show_alert=True)
    db.cancel_booking(bid)
    await cb.answer(f"Запись №{bid} отменена")
    text, markup = _my_screen(cb.from_user.id)
    await media.show(cb.message, "my", f"Запись №{bid} отменена — время освободилось для других.\n\n" + text, markup)
    await notify_admins(bot, admin_booking_text(b, "❌ <b>Клиент отменил запись</b>"))
    await sheets.update_booking(bid, "Статус", "отменена")


@router.callback_query(F.data.startswith("come:"))
async def cb_will_come(cb: CallbackQuery):
    await cb.answer("Отлично, ждём вас! Кофе будет готов ☕", show_alert=True)
