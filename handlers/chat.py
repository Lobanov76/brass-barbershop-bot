"""Свободный диалог: любое сообщение вне шагов записи отвечает AI-ассистент."""
from html import escape

from aiogram import Bot, F, Router
from aiogram.enums import ChatAction
from aiogram.filters import StateFilter
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

import ai
import db
import keyboards as kbd
from common import notify_admins

router = Router()
router.message.filter(F.chat.type == "private")


@router.message(StateFilter(None), F.text)
async def free_text(message: Message, bot: Bot):
    db.upsert_user(message.from_user.id, message.from_user.full_name, message.from_user.username)
    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    answer = await ai.ask(message.from_user.id, message.text)

    markup = kbd.book_inline() if answer.offer_booking else None
    await message.answer(answer.text, reply_markup=markup, parse_mode=None)

    if answer.escalate:
        qid = db.add_question(message.from_user.id, message.text)
        u = message.from_user
        who = escape(u.full_name) + (f" (@{u.username})" if u.username else "")
        user = db.get_user(u.id)
        phone = f"\n📞 {escape(user['phone'])}" if user and user["phone"] else ""
        await notify_admins(
            bot,
            f"🙋 <b>Вопрос для администратора</b> №{qid}\nОт: {who}{phone}\n\n«{escape(message.text)}»",
            reply_markup=InlineKeyboardMarkup(
                inline_keyboard=[[InlineKeyboardButton(text="✍️ Ответить клиенту", callback_data=f"ans:{u.id}:{qid}")]]
            ),
        )


@router.message(StateFilter(None), F.voice | F.photo | F.video | F.sticker | F.document | F.video_note)
async def non_text(message: Message):
    await message.answer("Пока я понимаю только текст 🙂 Напишите вопрос словами — отвечу сразу.", reply_markup=kbd.main_menu())
