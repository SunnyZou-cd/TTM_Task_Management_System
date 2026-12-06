"""Task and project records shared by the interface and planner."""

from datetime import date, timedelta
from uuid import uuid4

STATUSES = ("To do", "In progress", "Done")
PRIORITIES = ("High", "Normal", "Low")
COLORS = ("#6268A5", "#397470", "#855D49", "#83548E", "#4A7296")

TEMPLATES = {
    "Course study": (
        "Reading, assignments, and review",
        (
            ("Read the assigned material", 30, 1, "Normal"),
            ("Complete the assignment", 75, 3, "High"),
            ("Review notes and practice questions", 45, 5, "Normal"),
        ),
    ),
    "Work project": (
        "Scope, draft, review, and delivery",
        (
            ("Confirm the scope and deliverable", 25, 1, "Normal"),
            ("Prepare the first draft", 90, 3, "High"),
            ("Review feedback and revise", 45, 5, "Normal"),
            ("Send the final deliverable", 15, 6, "High"),
        ),
    ),
    "Blank project": ("Add your own tasks", ()),
}


def new_workspace():
    return {
        "projects": [], "tasks": [], "busy": [], "locks": [],
        "availability": [
            [[18 * 60, 21 * 60]] if weekday < 5 else [[10 * 60, 13 * 60]]
            for weekday in range(7)
        ],
    }


def make_task(title, project="", due="", minutes=0, priority="Normal",
              status="To do", notes=""):
    return {"id": uuid4().hex, "title": title.strip(), "project": project,
            "due": due, "minutes": minutes, "priority": priority,
            "status": status, "notes": notes}


def add_project(data, template, name, today=None):
    if template not in TEMPLATES:
        raise ValueError("Choose a project template.")
    name = name.strip()
    if not name:
        raise ValueError("Enter a project name.")
    if any(project["name"].casefold() == name.casefold() for project in data["projects"]):
        raise ValueError("A project with this name already exists.")
    today = today or date.today()
    project = {"id": uuid4().hex, "name": name, "template": template,
               "color": COLORS[len(data["projects"]) % len(COLORS)]}
    data["projects"].append(project)
    for title, minutes, offset, priority in TEMPLATES[template][1]:
        due = (today + timedelta(days=offset)).isoformat()
        data["tasks"].append(make_task(title, project["id"], due, minutes, priority))
    return project


def change_task(data, task):
    """Update or add a task, releasing its pinned blocks when it is completed."""
    if task["status"] == "Done":
        data["locks"] = [block for block in data["locks"] if block["task"] != task["id"]]
    for index, current in enumerate(data["tasks"]):
        if current["id"] == task["id"]:
            data["tasks"][index] = task
            return
    data["tasks"].append(task)


def delete_task(data, task_id):
    data["tasks"] = [task for task in data["tasks"] if task["id"] != task_id]
    data["locks"] = [block for block in data["locks"] if block["task"] != task_id]


def parse_due(value):
    if not value:
        return None
    try:
        day = date.fromisoformat(value)
        if day.isoformat() == value:
            return day
    except (ValueError, TypeError):
        pass
    raise ValueError("Use YYYY-MM-DD for the due date.")


def visible_tasks(data, view, query="", today=None):
    today = today or date.today()
    week_end = today + timedelta(days=7)
    names = {project["id"]: project["name"] for project in data["projects"]}
    query = query.strip().casefold()
    visible = []
    for task in data["tasks"]:
        done = task["status"] == "Done"
        due = parse_due(task["due"])
        if view == "done" and not done:
            continue
        if view != "done" and done and view in ("today", "upcoming"):
            continue
        if view == "today" and (due is None or due > today):
            continue
        if view == "upcoming" and (due is None or not today < due <= week_end):
            continue
        if view.startswith("project:") and task["project"] != view[8:]:
            continue
        searchable = " ".join((task["title"], task["notes"], names.get(task["project"], "")))
        if query and query not in searchable.casefold():
            continue
        visible.append(task)
    return sorted(visible, key=lambda task: (
        task["status"] == "Done", task["due"] or "9999-12-31",
        PRIORITIES.index(task["priority"]), task["title"].casefold(),
    ))
