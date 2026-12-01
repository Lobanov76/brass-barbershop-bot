"""Настройки бота. Все секреты берутся из файла .env (см. .env.example)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
# Юзернейм нашего бота: если токен окажется от другого бота, запуск остановится, ничего не меняя.
EXPECTED_BOT_USERNAME = os.getenv("EXPECTED_BOT_USERNAME", "brass_barber_demo_bot").strip().lstrip("@")

# Telegram ID администраторов через запятую. Узнать свой ID: команда /myid в боте.
ADMIN_IDS = [int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x.isdigit()]

# AI: можно указать один или оба ключа. Если первый не ответил — бот пробует второй.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
# У каждой модели свой бесплатный лимит: если основная упёрлась в лимит — пробуем запасные.
GEMINI_FALLBACK_MODELS = [m.strip() for m in os.getenv("GEMINI_FALLBACK_MODELS", "gemini-3-flash-preview").split(",") if m.strip()]
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()

# Google Таблица (необязательно)
GOOGLE_SHEET_ID = os.getenv("GOOGLE_SHEET_ID", "").strip()
GOOGLE_CREDENTIALS_FILE = BASE_DIR / os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials.json")

DB_PATH = BASE_DIR / os.getenv("DB_PATH", "barbershop.db")


def validate() -> None:
    if not BOT_TOKEN:
        raise SystemExit("Нет BOT_TOKEN в файле .env — возьмите токен у @BotFather.")
