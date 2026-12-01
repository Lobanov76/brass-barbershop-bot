"""Клавиатуры и кнопки."""
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup

BTN_BOOK = "📅 Записаться"
BTN_MY = "🗓 Мои записи"
BTN_SERVICES = "💈 Услуги и цены"
BTN_MASTERS = "✂️ Мастера"
BTN_LOCATION = "📍 Как нас найти"
BTN_ASK = "💬 Задать вопрос"
BTN_CANCEL = "↩️ Отмена"
MENU_BUTTONS = {BTN_BOOK, BTN_MY, BTN_SERVICES, BTN_MASTERS, BTN_LOCATION, BTN_ASK}

# Кнопки узнаём по словам, без эмодзи: так работают и старые клавиатуры, и кнопки, набранные вручную.
_MENU_WORDS = {
    "записаться": "book", "записатьсяонлайн": "book",
    "моизаписи": "my", "моязапись": "my",
    "услугиицены": "services", "услуги": "services", "цены": "services", "прайс": "services",
    "мастера": "masters", "наширабарберы": "masters",
    "какнаснайти": "location", "адрес": "location", "контакты": "location",
    "задатьвопрос": "ask",
}


def menu_key(text: str | None) -> str | None:
    import re

    return _MENU_WORDS.get(re.sub(r"[^a-zа-яё]", "", (text or "").lower()))


def is_menu(key: str):
    """Фильтр для хендлера: сообщение — это кнопка меню `key`."""
    return lambda message: menu_key(message.text) == key


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_BOOK)],
            [KeyboardButton(text=BTN_MY), KeyboardButton(text=BTN_SERVICES)],
            [KeyboardButton(text=BTN_MASTERS), KeyboardButton(text=BTN_LOCATION)],
            [KeyboardButton(text=BTN_ASK)],
        ],
        resize_keyboard=True,
        input_field_placeholder="Напишите вопрос — отвечу сразу",
    )


def phone_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="📱 Отправить мой номер", request_contact=True)], [KeyboardButton(text=BTN_CANCEL)]],
        resize_keyboard=True,
        one_time_keyboard=True,
        input_field_placeholder="+998 90 123 45 67",
    )


def cancel_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(keyboard=[[KeyboardButton(text=BTN_CANCEL)]], resize_keyboard=True)


def book_inline() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📅 Записаться", callback_data="book:start")]])
