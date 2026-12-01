"""Расчёт свободного времени у мастеров."""
from datetime import date, datetime, time, timedelta

import db
import knowledge as kb


def works_on(master_id: str, day: date) -> bool:
    return day.weekday() not in kb.MASTERS[master_id]["days_off"]


def free_slots(service_id: str, master_ids: list[str], day: date) -> list[tuple[datetime, str]]:
    """Список (время начала, мастер). Для «любого мастера» берём первого свободного."""
    dur = timedelta(minutes=kb.SERVICES[service_id].duration)
    earliest = kb.now() + timedelta(minutes=kb.MIN_LEAD_MIN)
    busy: dict[str, list[tuple[datetime, datetime]]] = {}
    for mid in master_ids:
        if works_on(mid, day):
            busy[mid] = [
                (datetime.strptime(s, kb.DT_FMT), datetime.strptime(e, kb.DT_FMT))
                for s, e in db.busy_intervals(mid, day.isoformat())
            ]

    result = []
    t = datetime.combine(day, time(kb.WORK_START_HOUR))
    close = datetime.combine(day, time(kb.WORK_END_HOUR))
    while t + dur <= close:
        if t >= earliest:
            for mid, intervals in busy.items():
                if all(t >= e or t + dur <= s for s, e in intervals):
                    result.append((t, mid))
                    break
        t += timedelta(minutes=kb.SLOT_STEP_MIN)
    return result


def booking_days() -> list[date]:
    today = kb.now().date()
    return [today + timedelta(days=i) for i in range(kb.BOOKING_DAYS_AHEAD)]
