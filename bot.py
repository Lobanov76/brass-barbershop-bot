"""Точка входа: python bot.py"""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

import config
import db
import sheets
from handlers import admin, booking, chat, feedback, menu
from reminders import reminder_loop


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    log = logging.getLogger("bot")
    config.validate()
    db.init()

    bot = Bot(config.BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher(storage=MemoryStorage())
    # Порядок важен: меню первым (работает из любого шага), AI-чат последним (ловит всё остальное).
    dp.include_routers(menu.router, admin.router, booking.router, feedback.router, chat.router)

    # Защита от чужого токена: проверяем, что это именно наш бот, ДО любых изменений его настроек.
    me = await bot.get_me()
    if config.EXPECTED_BOT_USERNAME and me.username.lower() != config.EXPECTED_BOT_USERNAME.lower():
        await bot.session.close()
        raise SystemExit(
            f"Токен принадлежит @{me.username}, а ожидается @{config.EXPECTED_BOT_USERNAME}. "
            "Бот не запущен и ничего не менял — проверьте BOT_TOKEN."
        )

    await bot.set_my_commands([
        BotCommand(command="start", description="Главное меню"),
        BotCommand(command="book", description="Записаться"),
        BotCommand(command="help", description="Помощь"),
    ])
    # Текст, который видно ещё ДО нажатия «Старт» (картинку к нему ставят в @BotFather → Edit Description Picture)
    try:
        await bot.set_my_description(
            "💈 Brass Barbershop — мужской барбершоп в центре Ташкента.\n\n"
            "Что умеет этот бот:\n"
            "📅 запись к мастеру за 30 секунд — 24/7\n"
            "💬 AI-администратор отвечает на любой вопрос сразу\n"
            "⏰ напомнит о визите, а отменить можно в один клик\n\n"
            "Русский · O'zbekcha · English\n\nНажмите «Старт» 👇"
        )
        await bot.set_my_short_description("Запись в барбершоп Brass за 30 секунд и AI-администратор 24/7 💈 Ташкент")
    except Exception as e:
        logging.getLogger("bot").warning("Не удалось обновить описание бота: %s", e)
    await bot.delete_webhook(drop_pending_updates=True)

    ai_list = [n for n, k in (("Gemini", config.GEMINI_API_KEY), ("Groq", config.GROQ_API_KEY)) if k] or ["нет — работает по FAQ"]
    log.info("Бот @%s запущен. AI: %s. Админы: %s. Google Sheets: %s",
             me.username, ", ".join(ai_list), config.ADMIN_IDS or "не заданы", "да" if sheets.enabled() else "нет")

    reminders_task = asyncio.create_task(reminder_loop(bot))
    try:
        await dp.start_polling(bot)
    finally:
        reminders_task.cancel()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit) as e:
        if isinstance(e, SystemExit) and e.code not in (None, 0):
            print(e.code)
