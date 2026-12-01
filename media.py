"""Экраны бота с анимациями (MP4-«гифки» из папки assets/).

Каждый экран = анимация + подпись + кнопки. Telegram после первой загрузки отдаёт file_id —
сохраняем его в assets/file_ids.json, чтобы дальше отправлять мгновенно, без повторной загрузки.
Если файла анимации нет — экран показывается обычным текстом, бот не ломается."""
import json
import logging
from pathlib import Path

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import FSInputFile, InputMediaAnimation, Message

import config

log = logging.getLogger(__name__)
ASSETS = config.BASE_DIR / "assets"
CACHE_FILE = ASSETS / "file_ids.json"

# экран → файл анимации
SCREENS = {
    "welcome": "welcome.mp4",
    "services": "services.mp4",
    "masters": "masters.mp4",
    "time": "time.mp4",
    "confirm": "confirm.mp4",
    "booked": "booked.mp4",
    "my": "my.mp4",
    "location": "location.mp4",
    "ask": "ask.mp4",
    "reminder": "reminder.mp4",
    "thanks": "thanks.mp4",
}


def _load_cache() -> dict:
    try:
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


_cache: dict[str, str] = _load_cache()


def _path(key: str) -> Path | None:
    p = ASSETS / SCREENS.get(key, "")
    return p if p.is_file() else None


def _source(key: str):
    """file_id из кэша (если файл не менялся) или сам файл."""
    p = _path(key)
    if not p:
        return None
    stamp = f"{key}:{p.stat().st_mtime_ns}"
    return _cache.get(stamp) or FSInputFile(p)


def _remember(key: str, msg: Message | bool | None) -> None:
    p = _path(key)
    if not p or not isinstance(msg, Message) or not msg.animation:
        return
    stamp = f"{key}:{p.stat().st_mtime_ns}"
    if _cache.get(stamp) != msg.animation.file_id:
        _cache[stamp] = msg.animation.file_id
        try:
            CACHE_FILE.write_text(json.dumps(_cache, ensure_ascii=False, indent=1), encoding="utf-8")
        except Exception as e:
            log.warning("Не удалось сохранить кэш file_id: %s", e)


async def send(target: Message, key: str, caption: str, reply_markup=None) -> Message:
    """Отправить новый экран в чат, где находится target."""
    src = _source(key)
    if src is None:
        return await target.answer(caption, reply_markup=reply_markup, disable_web_page_preview=True)
    try:
        msg = await target.answer_animation(src, caption=caption, reply_markup=reply_markup)
    except TelegramBadRequest as e:  # устаревший file_id и т.п. — грузим файл заново
        log.warning("Анимация %s: %s — загружаю файл заново", key, e)
        msg = await target.answer_animation(FSInputFile(_path(key)), caption=caption, reply_markup=reply_markup)
    _remember(key, msg)
    return msg


async def send_to(bot, chat_id: int, key: str, caption: str, reply_markup=None) -> Message:
    """Отправить экран по chat_id (для напоминаний, где нет входящего сообщения)."""
    src = _source(key)
    if src is None:
        return await bot.send_message(chat_id, caption, reply_markup=reply_markup)
    try:
        msg = await bot.send_animation(chat_id, src, caption=caption, reply_markup=reply_markup)
    except TelegramBadRequest:
        msg = await bot.send_animation(chat_id, FSInputFile(_path(key)), caption=caption, reply_markup=reply_markup)
    _remember(key, msg)
    return msg


async def show(message: Message, key: str, caption: str, reply_markup=None) -> Message:
    """Сменить экран в том же сообщении (плавно, без новых сообщений в чате).
    Если сообщение текстовое или старое — отправляем новый экран."""
    src = _source(key)
    try:
        if message.animation and src is not None:
            msg = await message.edit_media(InputMediaAnimation(media=src, caption=caption), reply_markup=reply_markup)
            _remember(key, msg)
            return msg if isinstance(msg, Message) else message
        if not message.animation and src is None and message.text is not None:
            await message.edit_text(caption, reply_markup=reply_markup, disable_web_page_preview=True)
            return message
    except TelegramBadRequest as e:
        if "not modified" in str(e):
            return message
        log.info("Не удалось отредактировать экран %s (%s) — отправляю новый", key, e)
    try:
        await message.delete()
    except Exception:
        pass
    return await send(message, key, caption, reply_markup)
