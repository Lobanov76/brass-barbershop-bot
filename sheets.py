"""Синхронизация записей с Google Таблицей (необязательно).
Если GOOGLE_SHEET_ID не задан или нет credentials.json — модуль просто ничего не делает."""
import asyncio
import logging

import config

log = logging.getLogger(__name__)
HEADER = ["ID", "Создано", "Дата и время", "Клиент", "Телефон", "Услуга", "Мастер", "Цена", "Статус", "Оценка"]
_ws = None


def enabled() -> bool:
    return bool(config.GOOGLE_SHEET_ID) and config.GOOGLE_CREDENTIALS_FILE.exists()


def _sheet():
    global _ws
    if _ws is None:
        import gspread

        gc = gspread.service_account(filename=str(config.GOOGLE_CREDENTIALS_FILE))
        _ws = gc.open_by_key(config.GOOGLE_SHEET_ID).sheet1
        if _ws.row_values(1) != HEADER:
            _ws.update([HEADER], "A1")
    return _ws


def _append(row: list) -> None:
    _sheet().append_row([str(x) for x in row], value_input_option="USER_ENTERED")


def _update(booking_id: int, col: str, value: str) -> None:
    ws = _sheet()
    cell = ws.find(str(booking_id), in_column=1)
    if cell:
        ws.update_cell(cell.row, HEADER.index(col) + 1, value)


async def append_booking(row: list) -> None:
    if enabled():
        try:
            await asyncio.to_thread(_append, row)
        except Exception as e:
            log.warning("Google Sheets: не удалось добавить запись: %s", e)


async def update_booking(booking_id: int, col: str, value: str) -> None:
    if enabled():
        try:
            await asyncio.to_thread(_update, booking_id, col, value)
        except Exception as e:
            log.warning("Google Sheets: не удалось обновить запись: %s", e)
