#!/usr/bin/env python3
"""Validate the public schedule payload before it can be deployed."""
import json
from datetime import date, datetime
from pathlib import Path

path = Path("data.json")
if not path.is_file():
    raise SystemExit("data.json не создан")

try:
    data = json.loads(path.read_text(encoding="utf-8"))
except (UnicodeDecodeError, json.JSONDecodeError) as exc:
    raise SystemExit(f"Некорректный JSON: {exc}")

if data.get("queue") != "6.1":
    raise SystemExit("В data.json указана неверная очередь")
if not isinstance(data.get("days"), list) or len(data["days"]) != 2:
    raise SystemExit("Ожидалось ровно два дня расписания")

try:
    updated_at = datetime.fromisoformat(data["updated_at"].replace("Z", "+00:00"))
except (KeyError, TypeError, ValueError):
    raise SystemExit("Отсутствует корректный updated_at")

parsed_dates = []
valid_statuses = {"off", "probably", "possible", "enable", "unknown"}
for day in data["days"]:
    try:
        parsed_dates.append(date.fromisoformat(day["date"]))
    except (KeyError, TypeError, ValueError):
        raise SystemExit("Некорректная дата в расписании")

    slots = day.get("slots")
    if not isinstance(slots, list) or len(slots) != 48:
        raise SystemExit(f"{day.get('date')}: ожидалось 48 получасовых интервалов")

    available = day.get("available")
    if not isinstance(available, bool):
        raise SystemExit(f"{day.get('date')}: отсутствует признак available")

    for index, slot in enumerate(slots):
        expected_start = f"{index // 2:02d}:{'30' if index % 2 else '00'}"
        next_index = index + 1
        expected_end = f"{next_index // 2:02d}:{'30' if next_index % 2 else '00'}"
        if slot.get("start") != expected_start or slot.get("end") != expected_end:
            raise SystemExit(f"{day.get('date')}: неверная граница интервала #{index + 1}")
        if slot.get("status") not in valid_statuses:
            raise SystemExit(f"{day.get('date')}: неизвестный статус интервала #{index + 1}")
        if not available and slot["status"] != "unknown":
            raise SystemExit(f"{day.get('date')}: недоступный день не должен выглядеть как подтверждённый")

if parsed_dates[1].toordinal() - parsed_dates[0].toordinal() != 1:
    raise SystemExit("Даты должны идти подряд")
if not any(day["available"] for day in data["days"]):
    raise SystemExit("Нет ни одного дня с подтверждённым расписанием")

print(
    f"JSON проверен: очередь 6.1, {parsed_dates[0]} и {parsed_dates[1]}, "
    "по 48 интервалов на день"
)
