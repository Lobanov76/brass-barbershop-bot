"""Общие помощники: уведомления админам и описание записи."""
import logging
from datetime import datetime
from html import escape

from aiogram import Bot

import config
import knowledge as kb

log = logging.getLogger(__name__)


async def notify_admins(bot: Bot, text: str, reply_markup=None) -> None:
    for admin_id in config.ADMIN_IDS:
        try:
            await bot.send_message(admin_id, text, reply_markup=reply_markup)
        except Exception as e:
            log.warning("Не удалось написать админу %s: %s", admin_id, e)


def booking_line(b) -> str:
    """Короткое описание записи. b — строка из БД."""
    start = datetime.strptime(b["start_at"], kb.DT_FMT)
    s = kb.SERVICES[b["service_id"]]
    m = kb.MASTERS[b["master_id"]]["name"]
    return f"{kb.WEEKDAYS[start.weekday()]} {start:%d.%m} в {start:%H:%M} — {s.name}, мастер {m} ({kb.fmt_price(s.price)})"


def admin_booking_text(b, title: str) -> str:
    return (
        f"{title}\n\n{escape(booking_line(b))}\n"
        f"👤 {escape(b['client_name'] or '')}, 📞 {escape(b['phone'] or '')}\n"
        f"Запись №{b['id']}"
    )
