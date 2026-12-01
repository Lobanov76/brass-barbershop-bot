"""База знаний барбершопа: всё, что бот и AI знают о заведении.
Чтобы адаптировать бота под другой барбершоп или салон — меняйте только этот файл."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

TZ = timezone(timedelta(hours=5))  # Ташкент, без перехода на летнее время
DT_FMT = "%Y-%m-%d %H:%M"
WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"]
WEEKDAYS_FULL = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]


def now() -> datetime:
    """Текущее время в Ташкенте (без tzinfo, чтобы сравнивать со временем записей)."""
    return datetime.now(TZ).replace(tzinfo=None)


SHOP = {
    "name": "Brass Barbershop",
    "address": "Ташкент, Мирабадский район, ул. Шота Руставели, 12",
    "landmark": "ориентир — напротив парка, вход со стороны улицы, вывеска из латуни",
    "lat": 41.2995,
    "lon": 69.2401,
    "phone": "+998 90 000-00-00 (демо)",
    "instagram": "@brass.barbershop (демо)",
    "hours_text": "ежедневно с 10:00 до 21:00, без выходных",
    "review_link": "https://2gis.uz/tashkent",
}
WORK_START_HOUR = 10
WORK_END_HOUR = 21
SLOT_STEP_MIN = 30
MIN_LEAD_MIN = 30  # нельзя записаться ближе чем за 30 минут
BOOKING_DAYS_AHEAD = 7


@dataclass(frozen=True)
class Service:
    id: str
    name: str
    price: int
    duration: int  # минуты
    about: str


SERVICES = {
    s.id: s
    for s in [
        Service("haircut", "Мужская стрижка", 150_000, 60, "консультация, мытьё головы, стрижка, укладка"),
        Service("fade", "Фейд / андеркат", 170_000, 60, "плавный переход от кожи, мытьё и укладка"),
        Service("combo", "Стрижка + борода", 220_000, 90, "полный образ: стрижка и моделирование бороды"),
        Service("beard", "Моделирование бороды", 100_000, 30, "форма, контур опасной бритвой, масло для бороды"),
        Service("shave", "Королевское бритьё", 130_000, 45, "бритьё опасной бритвой с горячими полотенцами"),
        Service("buzz", "Стрижка машинкой", 80_000, 30, "одна насадка по всей голове, окантовка"),
        Service("kids", "Детская стрижка (до 12 лет)", 100_000, 45, "спокойно и аккуратно, мультики на планшете"),
        Service("camo", "Камуфляж седины", 120_000, 30, "естественное тонирование седины, держится 4–6 недель"),
    ]
}

MASTERS = {
    "aziz": {
        "name": "Азиз",
        "about": "топ-барбер, 8 лет опыта, лучший по фейдам и современным стрижкам",
        "days_off": [0],  # понедельник
    },
    "timur": {
        "name": "Тимур",
        "about": "5 лет опыта, классика, бороды и королевское бритьё",
        "days_off": [2],  # среда
    },
    "daniil": {
        "name": "Даниил",
        "about": "3 года опыта, креативные и текстурные стрижки, отлично ладит с детьми",
        "days_off": [6],  # воскресенье
    },
}

POLICIES = [
    "Оплата: наличные, карты Uzcard, Humo, Visa, а также Click и Payme. Оплата после услуги.",
    "Отмена и перенос — бесплатно, сами в боте через «🗓 Мои записи». Просим отменять минимум за 2 часа.",
    "Опоздание больше 15 минут: мастер может сократить услугу или перенести запись, если следом клиент.",
    "Детей до 12 лет стрижём только в присутствии родителя.",
    "Скидка студентам 10% с понедельника по четверг с 10:00 до 16:00 при предъявлении студенческого.",
    "Каждая 6-я стрижка — со скидкой 50% (считаем автоматически по номеру телефона).",
    "Подарочные сертификаты на любую сумму от 100 000 сум, покупаются на месте, действуют 6 месяцев.",
    "Бесплатно для гостей: кофе, чай, вода, Wi-Fi. Есть бесплатная парковка у входа.",
    "Продаём укладочные средства (паста, глина, пудра) и уход для бороды; мастер подскажет, что подойдёт.",
    "Мастера говорят на русском, узбекском и английском.",
    "Можно прийти без записи, но тогда только если есть свободное окно — надёжнее записаться в боте.",
    "Женские стрижки не делаем — мы мужской барбершоп. Мальчиков стрижём с 3 лет.",
]


def fmt_price(n: int) -> str:
    return f"{n:,}".replace(",", " ") + " сум"


def map_link() -> str:
    return f"https://yandex.uz/maps/?pt={SHOP['lon']},{SHOP['lat']}&z=17&l=map"


def services_text() -> str:
    lines = [f"💈 <b>Услуги и цены {SHOP['name']}</b>\n"]
    for s in SERVICES.values():
        lines.append(f"• <b>{s.name}</b> — {fmt_price(s.price)}, {s.duration} мин\n  <i>{s.about}</i>")
    lines.append("\nОплата после услуги: наличные, карта, Click, Payme.")
    return "\n".join(lines)


def masters_text() -> str:
    lines = ["✂️ <b>Наши мастера</b>\n"]
    for m in MASTERS.values():
        off = ", ".join(WEEKDAYS_FULL[d] for d in m["days_off"])
        lines.append(f"• <b>{m['name']}</b> — {m['about']}. Выходной: {off}.")
    return "\n".join(lines)


def location_text() -> str:
    return (
        f"📍 <b>{SHOP['name']}</b>\n{SHOP['address']}\n<i>{SHOP['landmark']}</i>\n\n"
        f"🕙 {SHOP['hours_text']}\n📞 {SHOP['phone']}\n📸 Instagram: {SHOP['instagram']}\n"
        f"🚗 Бесплатная парковка у входа\n\n<a href=\"{map_link()}\">Открыть на карте</a>"
    )


def knowledge_for_ai() -> str:
    """Плоский текст базы знаний для системного промпта AI."""
    parts = [
        f"Название: {SHOP['name']} — мужской барбершоп.",
        f"Адрес: {SHOP['address']} ({SHOP['landmark']}). Карта: {map_link()}",
        f"Время работы: {SHOP['hours_text']}.",
        f"Телефон: {SHOP['phone']}. Instagram: {SHOP['instagram']}.",
        "Услуги (цена, длительность, что входит):",
    ]
    for s in SERVICES.values():
        parts.append(f"- {s.name}: {fmt_price(s.price)}, {s.duration} мин — {s.about}")
    parts.append("Цены одинаковые у всех мастеров.")
    parts.append("Мастера:")
    for m in MASTERS.values():
        off = ", ".join(WEEKDAYS_FULL[d] for d in m["days_off"])
        parts.append(f"- {m['name']}: {m['about']}; выходной — {off}")
    parts.append("Правила и полезное:")
    parts += [f"- {p}" for p in POLICIES]
    return "\n".join(parts)
