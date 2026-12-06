"""A synthetic board that can be reset for every live rehearsal."""

from datetime import date, datetime, time, timedelta
from uuid import uuid4

from planner import stamp
from tasks import add_project, make_task, new_workspace


def live_data(today=None):
    today = today or date.today()
    tomorrow = today + timedelta(days=1)
    next_day = tomorrow + timedelta(days=1)
    data = new_workspace()
    data["availability"] = [[[16 * 60, 19 * 60]] for _ in range(7)]
    data["availability"][today.weekday()] = []
    course = add_project(data, "Course study", "Data Structures", today)["id"]
    work = add_project(data, "Work project", "Client Website", today)["id"]
    data["tasks"] = [
        make_task("Submit the lab write-up", course, today.isoformat(), 0, "High",
                  "In progress", "Check the output against the example before submitting."),
        make_task("Share weekly meeting notes", work, today.isoformat(), 0, "Normal",
                  notes="Send the team a short summary and the open decisions."),
        make_task("Finish the problem set", course, tomorrow.isoformat(), 60, "High",
                  notes="Work through the graph traversal problems."),
        make_task("Review the homepage draft", work, tomorrow.isoformat(), 60, "Normal",
                  notes="Review the layout and collect feedback before the next meeting."),
        make_task("Review lecture notes", course, tomorrow.isoformat(), 50, "Low",
                  notes="Focus on breadth-first search and shortest paths."),
        make_task("Send the updated project brief", work, next_day.isoformat(), 45, "Normal"),
        make_task("Pick up printer paper"),
        make_task("Confirm the project scope", work, today.isoformat(), 25, "Normal", "Done"),
    ]
    data["busy"] = [{"id": uuid4().hex, "title": "Team call",
                     "start": stamp(datetime.combine(tomorrow, time(17))),
                     "end": stamp(datetime.combine(tomorrow, time(17, 30)))}]
    return data
