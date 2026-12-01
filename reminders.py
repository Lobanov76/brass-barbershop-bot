"""Фоновые задачи: напоминания за 24 ч и за 2 ч, после визита — просьба оценить."""
import asyncio
import logging
from datetime import datetime, timedelta

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import db
import knowledge as kb
import media
from common import booking_line

log = logging.getLogger(__name__)
CHECK_EVERY_SEC = 60


def _remind_kb(bid: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Приду", callback_data=f"come:{bid}"),
        InlineKeyboardButton(text="❌ Отменить", callback_data=f"cancel:{bid}"),
    ]])


def _rate_kb(bid: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="⭐" * n, callback_data=f"rate:{bid}:{n}") for n in range(1, 4)
    ], [
        InlineKeyboardButton(text="⭐" * n, callback_data=f"rate:{bid}:{n}") for n in range(4, 6)
    ]])


async def _tick(bot: Bot) -> None:
    now = kb.now()
    for b in db.active_bookings():
        start = datetime.strptime(b["start_at"], kb.DT_FMT)
        end = datetime.strptime(b["end_at"], kb.DT_FMT)
        created = datetime.strptime(b["created_at"], kb.DT_FMT)
        left = start - now
        line = booking_line(b)
        try:
            if not b["reminded_24"] and timedelta(hours=2) < left <= timedelta(hours=24) and start - created > timedelta(hours=24):
                db.set_flag(b["id"], "reminded_24")
                await media.send_to(
                    bot, b["user_id"], "reminder",
                    f"⏰ <b>Завтра ждём вас в Brass</b>\n\n{line}\n\nПланы не поменялись?",
                    _remind_kb(b["id"]),
                )
            elif not b["reminded_2"] and timedelta(0) < left <= timedelta(hours=2) and start - created > timedelta(hours=3):
                db.set_flag(b["id"], "reminded_2")
                await media.send_to(
                    bot, b["user_id"], "reminder",
                    f"💈 <b>Через 2 часа — ваше время</b>\n\n{line}\n📍 {kb.SHOP['address']}\n\n"
                    "Если планы изменились — отмените, пожалуйста, чтобы окно досталось другому.",
                    _remind_kb(b["id"]),
                )
            elif now >= end + timedelta(hours=1):
                db.mark_done(b["id"])
                if not b["feedback_asked"] and now - end < timedelta(hours=24):
                    db.set_flag(b["id"], "feedback_asked")
                    await media.send_to(
                        bot, b["user_id"], "thanks",
                        f"<b>Спасибо, что были у нас!</b> 🙏\n\nКак вам визит к мастеру {kb.MASTERS[b['master_id']]['name']}? "
                        "Одна оценка — и мы станем лучше:",
                        _rate_kb(b["id"]),
                    )
        except Exception as e:  # клиент заблокировал бота и т.п.
            log.warning("Напоминание по записи %s не отправлено: %s", b["id"], e)


async def reminder_loop(bot: Bot) -> None:
    while True:
        try:
            await _tick(bot)
        except Exception:
            log.exception("Ошибка в цикле напоминаний")
        await asyncio.sleep(CHECK_EVERY_SEC)
