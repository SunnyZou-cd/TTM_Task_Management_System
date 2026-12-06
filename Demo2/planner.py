"""Allocate estimated work to local calendar time by deadline and priority."""

from datetime import date, datetime, time, timedelta

from tasks import PRIORITIES, parse_due

DAYS = 7
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def timestamp(value):
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.isoformat(timespec="minutes") == value and parsed.tzinfo is None:
            return parsed
    except (ValueError, TypeError):
        pass
    raise ValueError("Use local date and time in the format YYYY-MM-DD HH:MM.")


def stamp(value):
    return value.isoformat(timespec="minutes")


def clock(value):
    return f"{value // 60:02d}:{value % 60:02d}"


def parse_clock(value):
    parts = value.split(":")
    if (len(parts) != 2 or any(len(part) != 2 or not part.isascii() or not part.isdecimal()
                               for part in parts)):
        raise ValueError("Use HH:MM for availability.")
    hour, minute = map(int, parts)
    if minute >= 60 or hour > 24 or (hour == 24 and minute):
        raise ValueError("Times must be between 00:00 and 24:00.")
    return hour * 60 + minute


def parse_hours(value):
    periods = []
    for item in value.split(",") if value.strip() else ():
        bounds = item.strip().split("-")
        if len(bounds) != 2:
            raise ValueError("Use ranges such as 18:00-21:00, separated by commas.")
        periods.append([parse_clock(bound.strip()) for bound in bounds])
    periods.sort()
    check_hours(periods)
    return periods


def check_hours(periods):
    previous_end = 0
    for start, end in periods:
        if not 0 <= previous_end <= start < end <= 1440:
            raise ValueError("Availability ranges must be ordered and may not overlap.")
        previous_end = end


def in_hours(availability, start, end):
    midnight = datetime.combine(start.date(), time())
    return any(
        midnight + timedelta(minutes=left) <= start and end <= midnight + timedelta(minutes=right)
        for left, right in availability[start.weekday()]
    )


def subtract(free, start, end):
    """Split every free interval touched by the occupied period."""
    result = []
    for left, right in free:
        if end <= left or right <= start:
            result.append((left, right))
            continue
        if left < start:
            result.append((left, start))
        if end < right:
            result.append((end, right))
    return result


def minutes_between(start, end):
    return int((end - start).total_seconds() // 60)


def next_minute(now):
    minute = now.replace(second=0, microsecond=0)
    return minute + timedelta(minutes=1) if now != minute else minute


def build_plan(data, now=None):
    now = next_minute(now or datetime.now())
    first_day = now.date()
    end_day = first_day + timedelta(days=DAYS)
    free = []
    for offset in range(DAYS):
        day = first_day + timedelta(days=offset)
        midnight = datetime.combine(day, time())
        for left, right in data["availability"][day.weekday()]:
            start = max(now, midnight + timedelta(minutes=left))
            end = midnight + timedelta(minutes=right)
            if start < end:
                free.append((start, end))
    for item in data["busy"]:
        free = subtract(free, timestamp(item["start"]), timestamp(item["end"]))

    blocks = []
    pinned_minutes = {}
    for lock in data["locks"]:
        start, end = timestamp(lock["start"]), timestamp(lock["end"])
        if end <= now or start.date() >= end_day:
            continue
        blocks.append({**lock, "locked": True})
        free = subtract(free, start, end)
        pinned_minutes[lock["task"]] = pinned_minutes.get(lock["task"], 0) + minutes_between(start, end)

    tasks = sorted(
        (task for task in data["tasks"] if task["status"] != "Done" and task["minutes"]),
        key=lambda task: (parse_due(task["due"]) or date.max,
                          PRIORITIES.index(task["priority"]), task["title"].casefold(), task["id"]),
    )
    unplaced = []
    for task in tasks:
        remaining = task["minutes"] - pinned_minutes.get(task["id"], 0)
        due = parse_due(task["due"])
        for start, end in free[:]:
            if remaining == 0 or (due is not None and start.date() > due):
                break
            while start < end and remaining:
                length = min(60, remaining, minutes_between(start, end))
                finish = start + timedelta(minutes=length)
                blocks.append({"task": task["id"], "start": stamp(start), "end": stamp(finish),
                               "locked": False})
                remaining -= length
                free = subtract(free, start, finish)
                start = finish
        if remaining:
            if due and due < first_day:
                reason = "Deadline has passed"
            elif due and due < end_day:
                reason = "Too little free time before the deadline"
            else:
                reason = "Too little free time in this plan"
            unplaced.append({"task": task["id"], "minutes": remaining, "reason": reason})

    blocks.sort(key=lambda block: block["start"])
    return {"start": first_day, "blocks": blocks, "unplaced": unplaced,
            "scheduled": sum(minutes_between(timestamp(block["start"]), timestamp(block["end"]))
                             for block in blocks)}
