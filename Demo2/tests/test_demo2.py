"""Regression checks for independent storage and the live rehearsal."""

from copy import deepcopy
from datetime import datetime, timedelta
from pathlib import Path
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest

from app import TaskManager
from dialogs import Editor
from planner import build_plan, parse_hours, stamp, timestamp
from sample import live_data
from storage import Store, validate
from tasks import add_project, change_task, make_task, new_workspace, visible_tasks

NOW = datetime(2026, 12, 6, 12)
WORK = Path(__file__).resolve().parents[2] / "work" / "demo2"


def children(widget, kind):
    result = []
    for child in widget.winfo_children():
        if isinstance(child, kind):
            result.append(child)
        result.extend(children(child, kind))
    return result


def button(parent, text):
    return next(child for child in children(parent, ttk.Button) if child.cget("text") == text)


class PlanTests(unittest.TestCase):
    def test_templates_and_today_view(self):
        data = new_workspace()
        course = add_project(data, "Course study", "History", NOW.date())
        work = add_project(data, "Work project", "Proposal", NOW.date())
        blank = add_project(data, "Blank project", "Personal", NOW.date())
        self.assertEqual([len(visible_tasks(data, "project:" + group["id"]))
                          for group in (course, work, blank)], [3, 4, 0])
        change_task(data, make_task("File reference", "", NOW.date().isoformat()))
        self.assertEqual([row["title"] for row in visible_tasks(data, "today", today=NOW.date())],
                         ["File reference"])
        self.assertEqual(len(visible_tasks(data, "upcoming", today=NOW.date())), 7)

    def test_replan_keeps_lock_and_gives_named_shortfall(self):
        data = live_data(NOW.date())
        result = build_plan(data, NOW)
        self.assertEqual(result["scheduled"], 195)
        self.assertEqual([item["minutes"] for item in result["unplaced"]], [20])
        first = result["blocks"][0]
        task = next(task for task in data["tasks"] if task["id"] == first["task"])
        self.assertEqual(task["title"], "Finish the problem set")
        data["locks"].append({key: first[key] for key in ("task", "start", "end")})
        data["busy"][0]["end"] = stamp(timestamp(data["busy"][0]["end"]) + timedelta(minutes=30))
        validate(data, NOW)
        before = deepcopy(data)
        result = build_plan(data, NOW)
        self.assertEqual(data, before)
        self.assertEqual(result["blocks"][0], {**first, "locked": True})
        self.assertEqual(result["scheduled"], 165)
        self.assertEqual([item["minutes"] for item in result["unplaced"]], [50])
        self.assertTrue(all(timestamp(item["start"]).hour >= 16 and
                            timestamp(item["end"]).hour <= 19 for item in result["blocks"]))

    def test_started_lock_stays_reserved_and_completion_releases_it(self):
        data = live_data(NOW.date())
        block = build_plan(data, NOW)["blocks"][0]
        data["locks"].append({key: block[key] for key in ("task", "start", "end")})
        started = timestamp(block["start"]) + timedelta(minutes=5)
        locked = next(item for item in build_plan(data, started)["blocks"] if item["locked"])
        self.assertEqual(locked["start"], block["start"])
        task = next(task for task in data["tasks"] if task["id"] == block["task"])
        change_task(data, {**task, "status": "Done"})
        self.assertEqual(data["locks"], [])
        self.assertFalse(any(item["task"] == task["id"] for item in build_plan(data, started)["blocks"]))

    def test_invalid_availability_and_overlap_with_lock(self):
        self.assertEqual(parse_hours("18:00-21:00, 10:00-11:30"), [[600, 690], [1080, 1260]])
        with self.assertRaisesRegex(ValueError, "may not overlap"):
            parse_hours("08:00-11:00, 10:00-12:00")
        data = live_data(NOW.date())
        block = build_plan(data, NOW)["blocks"][0]
        data["locks"].append({key: block[key] for key in ("task", "start", "end")})
        data["busy"][0]["start"] = block["start"]
        with self.assertRaisesRegex(ValueError, "Unlock"):
            validate(data, NOW)

    def test_storage_round_trip_and_stale_writer(self):
        WORK.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=WORK) as location:
            path = Path(location) / "test.sqlite3"
            first, other = Store(path), Store(path)
            self.assertEqual(first.load(), other.load())
            self.assertFalse(path.exists())
            data = live_data(NOW.date())
            first.save(data)
            with self.assertRaisesRegex(ValueError, "another window"):
                other.save(new_workspace())
            self.assertEqual(other.load(), data)
            data["tasks"][0]["status"] = "Done"
            other.save(data)
            self.assertEqual(Store(path).load(), data)


class TkFlowTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.addCleanup(self.root.destroy)
        self.app = TaskManager(self.root, live_data(NOW.date()), demo=True, now=lambda: NOW)
        self.root.update()

    def editor(self):
        return children(self.root, Editor)[0]

    def test_create_project_from_work_template_and_update_task(self):
        button(self.root, "New project").invoke()
        form = self.editor()
        children(form, ttk.Entry)[0].insert(0, "New project")
        children(form, ttk.Combobox)[0].current(1)
        button(form, "Create project").invoke()
        self.root.update()
        self.assertEqual(len(self.app.tree.get_children()), 4)
        button(self.root, "Today").invoke()
        self.assertEqual(len(self.app.tree.get_children()), 2)
        key = self.app.tree.get_children()[0]
        self.app.tree.selection_set(key)
        self.root.update()
        button(self.root, "Edit task").invoke()
        form = self.editor()
        children(form, ttk.Combobox)[-1].current(2)
        button(form, "Save task").invoke()
        self.root.update()
        self.assertFalse(self.app.tree.exists(key))
        button(self.root, "Completed").invoke()
        self.assertTrue(self.app.tree.exists(key))

    def test_live_planner_workflow(self):
        button(self.root, "Planner").invoke()
        button(self.root, "Availability").invoke()
        form = self.editor()
        self.assertEqual(len(children(form, ttk.Entry)), 7)
        button(form, "Cancel").invoke()
        button(self.root, "Generate plan").invoke()
        self.assertEqual(self.app.plan["scheduled"], 195)
        selector = children(self.app.inspector, ttk.Combobox)[0]
        selector.current(0)
        selector.event_generate("<<ComboboxSelected>>")
        self.root.update()
        button(self.root, "Lock block").invoke()
        original_lock = self.app.data["locks"][0].copy()
        selector = children(self.app.inspector, ttk.Combobox)[0]
        selector.current(1)
        selector.event_generate("<<ComboboxSelected>>")
        self.root.update()
        button(self.root, "Edit busy time").invoke()
        form = self.editor()
        end = children(form, ttk.Entry)[-1]
        end.delete(0, "end")
        end.insert(0, "2026-12-07 18:00")
        button(form, "Save").invoke()
        self.root.update()
        self.assertEqual(self.app.data["locks"], [original_lock])
        button(self.root, "Generate plan").invoke()
        self.assertEqual(self.app.plan["scheduled"], 165)
        self.assertEqual(self.app.plan["unplaced"][0]["minutes"], 50)
        self.assertTrue(self.app.plan["blocks"][0]["locked"])


if __name__ == "__main__":
    unittest.main()
