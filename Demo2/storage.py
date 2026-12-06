"""Local, version-checked workspace storage using the Python standard library."""

from contextlib import closing
from datetime import datetime
import json
from pathlib import Path
import sqlite3

from planner import check_hours, in_hours, minutes_between, timestamp
from tasks import COLORS, PRIORITIES, STATUSES, TEMPLATES, new_workspace, parse_due

SCHEMA = """
    CREATE TABLE IF NOT EXISTS workspace (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        revision INTEGER NOT NULL,
        contents TEXT NOT NULL
    )
"""


def unique_records(data, name):
    records = data[name]
    if not isinstance(records, list):
        raise ValueError(f"{name} must be a list.")
    by_id = {}
    for item in records:
        key = item["id"]
        if not isinstance(key, str) or not key or key in by_id:
            raise ValueError(f"Invalid or duplicate record in {name}.")
        by_id[key] = item
    return by_id


def validate(data, now=None):
    now = now or datetime.now()
    try:
        projects = unique_records(data, "projects")
        tasks = unique_records(data, "tasks")
        busy = unique_records(data, "busy")
        names = set()
        for project in projects.values():
            name = project["name"].strip().casefold()
            if (not name or name in names or project["color"] not in COLORS
                    or project["template"] not in TEMPLATES):
                raise ValueError("Invalid or duplicate project.")
            names.add(name)
        for task in tasks.values():
            if not task["title"].strip():
                raise ValueError("Enter a task title.")
            if task["project"] != "" and task["project"] not in projects:
                raise ValueError("This task's project could not be found.")
            if not isinstance(task["notes"], str) or not isinstance(task["due"], str):
                raise ValueError("Invalid task details.")
            parse_due(task["due"])
            if task["status"] not in STATUSES or task["priority"] not in PRIORITIES:
                raise ValueError("Invalid task status or priority.")
            if type(task["minutes"]) is not int or not 0 <= task["minutes"] <= 10080:
                raise ValueError("Set estimated minutes between 0 and 10,080. Use 0 to skip planning.")
        availability = data["availability"]
        if len(availability) != 7:
            raise ValueError("Availability needs seven days.")
        for day in availability:
            if not isinstance(day, list) or any(
                    not isinstance(period, list) or len(period) != 2 or
                    any(type(value) is not int for value in period) for period in day):
                raise ValueError("Invalid availability ranges.")
            check_hours(day)
        busy_times = []
        for event in busy.values():
            start, end = timestamp(event["start"]), timestamp(event["end"])
            if not event["title"].strip() or start >= end:
                raise ValueError("Busy time needs a title and an end after its start.")
            busy_times.append((start, end))
        if not isinstance(data["locks"], list):
            raise ValueError("Invalid locked blocks.")
        occupied = []
        totals = {}
        for block in data["locks"]:
            start, end = timestamp(block["start"]), timestamp(block["end"])
            task = tasks[block["task"]]
            if start >= end or task["status"] == "Done":
                raise ValueError("Invalid locked study or work block.")
            if end <= now:
                continue
            due = parse_due(task["due"])
            if ((due and start.date() > due) or not in_hours(availability, start, end)
                    or any(start < right and left < end for left, right in busy_times + occupied)):
                raise ValueError("Unlock the affected block before changing its time or deadline.")
            occupied.append((start, end))
            total = totals.get(task["id"], 0) + minutes_between(start, end)
            if total > task["minutes"]:
                raise ValueError("Unlock blocks before reducing the estimate below locked time.")
            totals[task["id"]] = total
    except (AttributeError, KeyError, TypeError, OverflowError) as exc:
        raise ValueError("Invalid workspace data.") from exc


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.revision = 0

    def load(self):
        if not self.path.exists():
            return new_workspace()
        with closing(sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
            row = connection.execute("SELECT revision, contents FROM workspace WHERE id = 1").fetchone()
        if row is None:
            return new_workspace()
        revision, raw = row
        data = json.loads(raw)
        validate(data)
        self.revision = revision
        return data

    def save(self, data):
        validate(data)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        raw = json.dumps(data, ensure_ascii=False)
        revision = self.revision + 1
        with closing(sqlite3.connect(self.path)) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute(SCHEMA)
            row = connection.execute("SELECT revision FROM workspace WHERE id = 1").fetchone()
            if (row[0] if row else 0) != self.revision:
                raise ValueError("This workspace changed in another window. Reopen it before editing.")
            connection.execute("INSERT OR REPLACE INTO workspace VALUES (1, ?, ?)", (revision, raw))
        self.revision = revision
