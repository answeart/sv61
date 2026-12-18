#!/usr/bin/env python3
"""Fetch Mykolaivoblenergo schedule and produce data.json for GitHub Pages."""
import json
import time
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

BASE = "https://off.energy.mk.ua"
TZ = ZoneInfo("Europe/Kyiv")
URLS = {
    "queues": BASE + "/api/outage-queue/by-type/3",
    "times": BASE + "/api/schedule/time-series",
    "active": BASE + "/api/v2/schedule/active",
}


def get_json(url):
    last = None
    for attempt in range(4):
        try:
            req = Request(
                url,
                headers={
                    "User-Agent": "sv61-schedule/1.0 (+GitHub Actions)",
                    "Accept": "application/json",
                },
            )
            with urlopen(req, timeout=25) as response:
                if response.status != 200:
                    raise RuntimeError(f"HTTP {response.status} for {url}")
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            last = exc
            if attempt < 3:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Не удалось получить {url}: {last}")


def rows(value):
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        for key in ("data", "items", "result", "rows"):
            if isinstance(value.get(key), list):
                return value[key]
    raise RuntimeError("Неожиданный формат ответа API")


def main():
    queues = rows(get_json(URLS["queues"]))
    times = rows(get_json(URLS["times"]))
    active = rows(get_json(URLS["active"]))

    queue = next(
        (q for q in queues if str(q.get("name", "")).strip() == "6.1"),
        None,
    )
    if not queue:
        raise RuntimeError("Очередь 6.1 не найдена в официальном API")
    qid = queue.get("id")
    if qid is None:
        raise RuntimeError("У очереди 6.1 отсутствует id")

    time_map = {}
    for item in times:
        tid = item.get("id")
        start, end = item.get("start"), item.get("end")
        if tid is not None and start and end:
            time_map[int(tid)] = (start[:5], end[:5])
    if not time_map:
        raise RuntimeError("API не вернуло интервалы времени")

    today = datetime.now(TZ).date()
    days = []
    for offset in (0, 1):
        target = today.fromordinal(today.toordinal() + offset)
        selected_day = None
        for day in active:
            raw_from = day.get("from")
            if not raw_from:
                continue
            try:
                dt = datetime.fromisoformat(
                    raw_from.replace("Z", "+00:00")
                ).astimezone(TZ)
            except ValueError:
                continue
            if dt.date() == target:
                selected_day = day
                break

        default_status = "enable" if selected_day else "unknown"
        default_type = "ENABLE" if selected_day else None
        slots = [
            {
                "start": f"{i // 2:02d}:{'30' if i % 2 else '00'}",
                "end": f"{(i + 1) // 2:02d}:{'30' if (i + 1) % 2 else '00'}",
                "status": default_status,
                "type": default_type,
            }
            for i in range(48)
        ]

        if selected_day:
            for item in selected_day.get("series", []):
                if str(item.get("outage_queue_id")) != str(qid):
                    continue
                try:
                    interval = time_map.get(int(item.get("time_series_id", -1)))
                except (TypeError, ValueError):
                    interval = None
                if not interval:
                    continue

                start, end = interval
                try:
                    first = int(start[:2]) * 2 + int(start[3:5]) // 30
                    last = int(end[:2]) * 2 + int(end[3:5]) // 30
                except (ValueError, IndexError):
                    continue

                status_type = str(item.get("type", "")).strip().upper()
                normalized_type = status_type.replace("-", "_").replace(" ", "_")

                # The operator API now exposes a separate "possible outage" state.
                # Treat all of its known naming variants as the same yellow
                # half-hour state used by the UI, rather than silently turning
                # these intervals into UNKNOWN and breaking the schedule.
                is_possible_off = (
                    normalized_type in {
                        "POSSIBLE_OFF", "OFF_POSSIBLE", "POSSIBLE_OUTAGE",
                        "OUTAGE_POSSIBLE", "MAYBE_OFF", "MAYBE_OUTAGE",
                        "POSSIBLE", "MAYBE", "UNCERTAIN_OFF",
                        "POTENTIAL_OFF", "POSSIBLE_DISCONNECTION",
                        "DISCONNECTION_POSSIBLE",
                    }
                    or (
                        ("POSSIBLE" in normalized_type or "MAYBE" in normalized_type)
                        and any(token in normalized_type for token in ("OFF", "OUTAGE", "DISCONNECT"))
                    )
                )

                status = (
                    "off" if normalized_type in ("OFF", "SURE_OFF")
                    else "possible" if is_possible_off
                    else "probably" if normalized_type in ("PROBABLY_OFF", "PROBABLE_OFF")
                    else "enable" if normalized_type in ("ENABLE", "ON", "POWER_ON")
                    else "unknown"
                )
                for i in range(max(0, first), min(48, last)):
                    slots[i]["status"] = status
                    slots[i]["type"] = status_type or None

        days.append({
            "date": target.isoformat(),
            "slots": slots,
            "available": selected_day is not None,
        })

    if not any(day["available"] for day in days):
        raise RuntimeError(
            "API не вернуло расписание ни на сегодня, ни на завтра; "
            "не публикуем пустые данные"
        )

    result = {
        "queue": "6.1",
        "region": "Николаевская область",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "source": BASE,
        "days": days,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, separators=(",", ":"))
    print("Готово: очередь 6.1, даты", ", ".join(d["date"] for d in days))


if __name__ == "__main__":
    main()
