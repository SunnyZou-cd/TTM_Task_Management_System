"""Synthetic data for a repeatable Demo 1 recording."""

from datetime import date, timedelta

from .scheduler import new_data, parse_time


def recording_data(today=None):
    tomorrow = (today or date.today()) + timedelta(days=1)
    following = tomorrow + timedelta(days=1)
    starts = parse_time(f"{tomorrow} 18:00")
    deadline = parse_time(f"{tomorrow} 20:30")
    data = new_data()
    for number, title in enumerate(("Math problem set", "Python lab", "Physics review"), 1):
        data["tasks"].append({"id": number, "title": title, "start": starts,
                              "deadline": deadline, "total": 60, "remaining": 60,
                              "importance": 4, "splittable": True})
    data["tasks"].append({"id": 4, "title": "Read the lab handout",
                          "start": parse_time(f"{following} 18:00"),
                          "deadline": parse_time(f"{following} 20:00"),
                          "total": 30, "remaining": 30, "importance": 3, "splittable": True})
    data["busy"].append({"id": 1, "title": "Evening class", "start": parse_time(f"{tomorrow} 19:00"),
                         "end": parse_time(f"{tomorrow} 19:30")})
    return data
