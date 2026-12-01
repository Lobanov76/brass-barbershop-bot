"""/start, команды и кнопки главного меню. Кнопки меню работают из любого шага."""
from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

import ai
import db
import keyboards as kbd
import knowledge as kb
import media
from handlers.booking import show_my_bookings, start_booking

router = Router()


def _welcome(first_name: str) -> str:
    return (
        f"<b>{first_name}, добро пожаловать в Brass</b> 💈\n\n"
        "Барбершоп в центре Ташкента: кирпич, латунь, живые растения и запах хорошего кофе.\n\n"
        "📅 Запись к мастеру — за 30 секунд\n"
        "💬 Любой вопрос — просто напишите, отвечу сразу\n"
        "🌐 Русский · O'zbekcha · English\n\n"
        "<i>Меню — внизу экрана 👇</i>"
    )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    ai.reset(message.from_user.id)
    db.upsert_user(message.from_user.id, message.from_user.full_name, message.from_user.username)
    await media.send(message, "welcome", _welcome(message.from_user.first_name), kbd.main_menu())


@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "Кнопки меню внизу экрана — запись, ваши записи, услуги, мастера и адрес.\n"
        "Любой вопрос можно просто написать сообщением.\n\n/start — главное меню\n/myid — ваш Telegram ID",
        reply_markup=kbd.main_menu(),
    )


@router.message(Command("myid"))
async def cmd_myid(message: Message):
    await message.answer(f"Ваш Telegram ID: <code>{message.from_user.id}</code>")


@router.message(kbd.is_menu("book"))
async def btn_book(message: Message, state: FSMContext):
    db.upsert_user(message.from_user.id, message.from_user.full_name, message.from_user.username)
    await start_booking(message, state)


@router.message(Command("book"))
async def cmd_book(message: Message, state: FSMContext):
    await btn_book(message, state)


@router.message(kbd.is_menu("my"))
async def btn_my(message: Message, state: FSMContext):
    await state.clear()
    await show_my_bookings(message, message.from_user.id)


@router.message(kbd.is_menu("services"))
async def btn_services(message: Message, state: FSMContext):
    await state.clear()
    await media.send(message, "services", kb.services_text(), kbd.book_inline())


@router.message(kbd.is_menu("masters"))
async def btn_masters(message: Message, state: FSMContext):
    await state.clear()
    await media.send(message, "masters", kb.masters_text(), kbd.book_inline())


@router.message(kbd.is_menu("location"))
async def btn_location(message: Message, state: FSMContext):
    await state.clear()
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🗺 Открыть на карте", url=kb.map_link())],
        [InlineKeyboardButton(text="📅 Записаться", callback_data="book:start")],
    ])
    await media.send(message, "location", kb.location_text(), markup)


@router.message(kbd.is_menu("ask"))
async def btn_ask(message: Message, state: FSMContext):
    await state.clear()
    await media.send(
        message,
        "ask",
        "<b>Спросите что угодно</b> 💬\n\n"
        "Я AI-администратор Brass и отвечаю сразу, днём и ночью.\n\n"
        "Например:\n"
        "• <i>Какая стрижка подойдёт к круглому лицу?</i>\n"
        "• <i>Чем фейд отличается от андерката?</i>\n"
        "• <i>Можно оплатить через Payme?</i>\n\n"
        "Просто напишите сообщение 👇",
    )
