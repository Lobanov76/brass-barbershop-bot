"""AI-ассистент барбершопа.

Как работает:
1. Сначала пробуем Gemini (бесплатный ключ из Google AI Studio), потом Groq (тоже бесплатный).
2. Если ни один AI не ответил или ключей нет — отвечаем по встроенным FAQ, бот не молчит.
3. AI сам решает, звать ли администратора, — только по строгому списку причин (тег [ADMIN]).
   Если клиенту пора записаться — ставит тег [BOOK], и бот показывает кнопку записи.
"""
import logging
import re
from collections import defaultdict, deque
from dataclasses import dataclass

import aiohttp

import config
import knowledge as kb

log = logging.getLogger(__name__)

HISTORY_LEN = 12  # сколько последних сообщений диалога помнить
_history: dict[int, deque] = defaultdict(lambda: deque(maxlen=HISTORY_LEN))
_TAG_RE = re.compile(r"\[(ADMIN|BOOK)\]", re.IGNORECASE)


@dataclass
class Answer:
    text: str
    escalate: bool = False
    offer_booking: bool = False


def _system_prompt() -> str:
    now = kb.now()
    is_open = kb.WORK_START_HOUR <= now.hour < kb.WORK_END_HOUR
    return f"""Ты — администратор барбершопа «{kb.SHOP['name']}» в Ташкенте и отвечаешь клиентам в Telegram.
Сегодня {kb.WEEKDAYS_FULL[now.weekday()]}, {now:%d.%m.%Y}, время в Ташкенте {now:%H:%M}. Барбершоп сейчас {"открыт" if is_open else "закрыт"}.

КАК ОТВЕЧАТЬ
- Решай вопрос сам и сразу. Коротко (обычно 1–4 предложения), тепло, на «вы», как живой опытный администратор.
- Пиши простым текстом: без markdown, звёздочек, решёток и таблиц. Можно 1 эмодзи.
- Отвечай на языке клиента: русский, узбекский (латиница или кириллица — как пишет клиент) или английский.
- Факты бери ТОЛЬКО из базы знаний ниже. Никогда не выдумывай цены, скидки, акции, услуги, мастеров и адреса.
- Если клиент хочет записаться, спрашивает про свободное время, или ты советуешь услугу — предложи записаться и поставь в конце тег [BOOK]: у клиента появится кнопка записи. В чате ты записать не можешь, свободные окна видны при записи через кнопку (это 30 секунд).
- Отменить или перенести запись клиент может сам — кнопка «🗓 Мои записи» (перенос = отменить и записаться на новое время).
- Ты разбираешься в мужских стрижках, бороде и уходе: советуй стрижку под форму лица и тип волос, рассказывай про уход, как часто стричься, чем фейд отличается от андерката и т.п. Отвечай уверенно и предлагай подходящего мастера.
- Если вопрос не про барбершоп, стрижки, уход или внешность — ответь одной вежливой фразой и верни разговор к делу.
- Если клиент просто здоровается или благодарит — ответь коротко и по-человечески.

КОГДА ЗВАТЬ АДМИНИСТРАТОРА — ТОЛЬКО В ЭТИХ СЛУЧАЯХ
1. Жалоба: недоволен стрижкой, мастером или обслуживанием.
2. Деньги: возврат, спор по оплате, двойное списание.
3. Групповой или корпоративный заказ (3 и больше человек сразу), выезд мастера, свадьба, мероприятие.
4. Сотрудничество, реклама, вакансии, аренда кресла.
5. Забытые или потерянные вещи.
6. Клиент прямо просит живого человека, администратора или менеджера.
7. Без факта, которого нет в базе знаний, вопрос никак не решить (например, медицинская проблема кожи головы).
В этих случаях кратко посочувствуй или поблагодари, скажи, что передал вопрос администратору и он ответит в рабочее время в течение 15 минут, и поставь в конце тег [ADMIN].
Во ВСЕХ остальных случаях отвечай сам и НЕ ставь [ADMIN]: цены, услуги, мастера, время работы, адрес, парковка, оплата, скидки, сертификаты, дети, советы по стилю и уходу — всегда твоя зона.

БАЗА ЗНАНИЙ
{kb.knowledge_for_ai()}"""


async def _ask_gemini_any(session: aiohttp.ClientSession, system: str, messages: list[dict]) -> str:
    """Основная модель Gemini, при лимите/ошибке — запасные модели (у каждой свой лимит)."""
    last_error: Exception | None = None
    for model in [config.GEMINI_MODEL, *config.GEMINI_FALLBACK_MODELS]:
        try:
            return await _ask_gemini(session, system, messages, model=model)
        except Exception as e:
            log.warning("Gemini %s: %s", model, str(e)[:150])
            last_error = e
    raise last_error or RuntimeError("Gemini недоступен")


async def _ask_gemini(session: aiohttp.ClientSession, system: str, messages: list[dict], thinking_off: bool = True, model: str | None = None) -> str:
    model = model or config.GEMINI_MODEL
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in messages]
    gen_cfg: dict = {"temperature": 0.4, "maxOutputTokens": 700}
    if thinking_off:
        gen_cfg["thinkingConfig"] = {"thinkingBudget": 0}  # без «раздумий» — отвечает сразу
    body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": contents, "generationConfig": gen_cfg}
    async with session.post(url, json=body, headers={"x-goog-api-key": config.GEMINI_API_KEY}) as r:
        data = await r.json(content_type=None)
        if r.status == 400 and thinking_off:
            # Некоторые модели не принимают thinkingConfig — пробуем без него.
            return await _ask_gemini(session, system, messages, thinking_off=False, model=model)
        if r.status != 200:
            raise RuntimeError(f"Gemini {r.status}: {str(data)[:300]}")
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


async def _ask_groq(session: aiohttp.ClientSession, system: str, messages: list[dict]) -> str:
    body = {
        "model": config.GROQ_MODEL,
        "messages": [{"role": "system", "content": system}, *messages],
        "temperature": 0.4,
        "max_tokens": 700,
    }
    headers = {"Authorization": f"Bearer {config.GROQ_API_KEY}"}
    async with session.post("https://api.groq.com/openai/v1/chat/completions", json=body, headers=headers) as r:
        data = await r.json(content_type=None)
        if r.status != 200:
            raise RuntimeError(f"Groq {r.status}: {str(data)[:300]}")
    return data["choices"][0]["message"]["content"].strip()


def _parse(raw: str) -> Answer:
    tags = {t.upper() for t in _TAG_RE.findall(raw)}
    text = _TAG_RE.sub("", raw).replace("**", "").strip()
    return Answer(text=text, escalate="ADMIN" in tags, offer_booking="BOOK" in tags)


async def ask(user_id: int, question: str) -> Answer:
    history = _history[user_id]
    messages = [*history, {"role": "user", "content": question}]
    system = _system_prompt()

    providers = []
    if config.GEMINI_API_KEY:
        providers.append(("Gemini", _ask_gemini_any))
    if config.GROQ_API_KEY:
        providers.append(("Groq", _ask_groq))

    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for name, fn in providers:
            try:
                raw = await fn(session, system, messages)
                if raw:
                    history.append({"role": "user", "content": question})
                    history.append({"role": "assistant", "content": raw})
                    return _parse(raw)
            except Exception as e:  # сеть, лимиты, неверный ключ — пробуем следующий
                log.warning("AI %s не ответил: %s", name, e)

    return faq_answer(question)


def reset(user_id: int) -> None:
    _history.pop(user_id, None)


# ---------- Запасной режим без AI: ответы по ключевым словам ----------
def _faq() -> list[tuple[str, str]]:
    return [
        (r"администратор|менеджер|живо\w* человек|оператор|жалоб|недовол|возврат|верните", "Передал ваш вопрос администратору — он ответит в течение 15 минут в рабочее время. [ADMIN]"),
        (r"цен|стоит|стоимост|прайс|сколько|narx|price", kb.services_text().replace("<b>", "").replace("</b>", "").replace("<i>", "").replace("</i>", "") + " [BOOK]"),
        (r"адрес|где вы|наход|как добрат|локац|manzil|address|location", f"Мы находимся по адресу: {kb.SHOP['address']} ({kb.SHOP['landmark']}). Карта: {kb.map_link()}"),
        (r"врем|час|до скольки|работаете|открыт|выходн|ish vaqt|hours|open", f"Работаем {kb.SHOP['hours_text']}. [BOOK]"),
        (r"оплат|карт|налич|click|payme|humo|uzcard", kb.POLICIES[0]),
        (r"парков", "Да, у входа есть бесплатная парковка."),
        (r"ребен|ребён|дет|сын|bola|kid", "Детская стрижка (до 12 лет) — 100 000 сум, 45 минут. Стрижём мальчиков с 3 лет, в присутствии родителя. С детьми особенно хорошо ладит мастер Даниил. [BOOK]"),
        (r"сертификат|подар", kb.POLICIES[6]),
        (r"скидк|акци|chegirma|discount", f"{kb.POLICIES[4]} {kb.POLICIES[5]}"),
        (r"женщ|девуш|ayol", "Мы мужской барбершоп, поэтому женские стрижки не делаем. Мальчиков стрижём с 3 лет."),
        (r"бород|soqol|beard|брить", "По бородам и королевскому бритью лучший у нас — Тимур. Моделирование бороды — 100 000 сум, стрижка + борода — 220 000 сум. [BOOK]"),
        (r"запис|свобод|окн|yozil|book","Записаться можно прямо здесь за 30 секунд — нажмите кнопку ниже. [BOOK]"),
        (r"отмен|перенес", "Отменить или перенести запись можно в разделе «🗓 Мои записи»."),
        (r"привет|здравств|салам|salom|hello|hi\b", f"Здравствуйте! Это {kb.SHOP['name']} 💈 Подскажу по услугам, ценам и мастерам или помогу записаться."),
    ]


def faq_answer(question: str) -> Answer:
    q = question.lower()
    for pattern, answer in _faq():
        if re.search(pattern, q):
            return _parse(answer)
    return Answer(
        text="Секунду не могу подключиться к ассистенту 🙏 Спросите про цены, мастеров, адрес или время работы — "
        "или напишите «администратор», и вам ответит человек."
    )
