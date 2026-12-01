"""Панель администратора: записи на сегодня/завтра, статистика, ответы клиентам."""
from datetime import timedelta
from html import escape

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

import config
import db
import keyboards as kbd
import knowledge as kb

router = Router()


def is_admin(uid: int) -> bool:
    return uid in config.ADMIN_IDS


class AdminReply(StatesGroup):
    text = State()


def _day_report(day) -> str:
    rows = db.bookings_on_day(day.isoformat())
    title = f"📋 <b>Записи на {kb.WEEKDAYS[day.weekday()]} {day:%d.%m}</b> — {len(rows)}"
    if not rows:
        return title + "\n\nПока пусто."
    lines = [title, ""]
    for r in rows:
        s = kb.SERVICES[r["service_id"]]
        status = " ✔️" if r["status"] == "done" else ""
        lines.append(
            f"<b>{r['start_at'][11:]}</b> {kb.MASTERS[r['master_id']]['name']} · {s.name}{status}\n"
            f"   {escape(r['client_name'] or '')}, {escape(r['phone'] or '')}"
        )
    revenue = sum(kb.SERVICES[r["service_id"]].price for r in rows)
    lines.append(f"\n💰 Ожидаемая выручка: {kb.fmt_price(revenue)}")
    return "\n".join(lines)


@router.message(Command("admin"))
async def cmd_admin(message: Message):
    if not is_admin(message.from_user.id):
        return await message.answer("Эта команда только для администратора.")
    await message.answer(
        "🛠 <b>Панель администратора</b>\n\n/today — записи на сегодня\n/tomorrow — записи на завтра\n/stats — статистика\n\n"
        "Новые записи, отмены, вопросы клиентов и плохие отзывы приходят сюда автоматически."
    )


@router.message(Command("today"))
async def cmd_today(message: Message):
    if is_admin(message.from_user.id):
        await message.answer(_day_report(kb.now().date()))


@router.message(Command("tomorrow"))
async def cmd_tomorrow(message: Message):
    if is_admin(message.from_user.id):
        await message.answer(_day_report(kb.now().date() + timedelta(days=1)))


@router.message(Command("stats"))
async def cmd_stats(message: Message):
    if not is_admin(message.from_user.id):
        return
    s = db.stats()
    await message.answer(
        "📊 <b>Статистика</b>\n\n"
        f"Клиентов в боте: {s['users']}\n"
        f"Активных записей: {s['active']}\n"
        f"Завершённых визитов: {s['done']}\n"
        f"Отмен: {s['cancelled']}\n"
        f"Средняя оценка: {s['rating'] or '—'}\n"
        f"Вопросов администратору: {s['questions']} (без ответа: {s['open_questions']})"
    )


@router.callback_query(F.data.startswith("ans:"))
async def cb_answer(cb: CallbackQuery, state: FSMContext):
    if not is_admin(cb.from_user.id):
        return await cb.answer("Только для администратора", show_alert=True)
    _, uid, qid = cb.data.split(":")
    await state.set_state(AdminReply.text)
    await state.update_data(reply_to=int(uid), qid=int(qid))
    await cb.answer()
    await cb.message.answer("Напишите ответ клиенту одним сообщением:", reply_markup=kbd.cancel_kb())


@router.message(AdminReply.text, F.text == kbd.BTN_CANCEL)
async def admin_reply_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Ответ отменён.", reply_markup=kbd.main_menu())


@router.message(AdminReply.text, F.text)
async def admin_reply_send(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    await state.clear()
    try:
        await bot.send_message(data["reply_to"], f"💬 <b>Ответ администратора:</b>\n\n{escape(message.text)}")
    except Exception:
        return await message.answer("Не удалось доставить: клиент, возможно, заблокировал бота.", reply_markup=kbd.main_menu())
    if data.get("qid"):
        db.mark_answered(data["qid"])
    await message.answer("✅ Ответ отправлен клиенту.", reply_markup=kbd.main_menu())
