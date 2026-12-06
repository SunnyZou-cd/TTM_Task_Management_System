"""Regression checks for independent storage and the live rehearsal."""

from copy import deepcopy
from datetime import datetime, time, timedelta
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

    def calendar_position(self, day_index, hour, minute):
        calendar = self.app.calendar
        column = (calendar.canvas.winfo_width() - calendar.GUTTER) / 7
        return {
            "x": round(calendar.GUTTER + (day_index + 0.5) * column),
            "y": round(calendar.y(hour * 60 + minute) - calendar.canvas.canvasy(0)),
        }

    def drag(self, day_index, first, last):
        canvas = self.app.calendar.canvas
        start = self.calendar_position(day_index, *first)
        end = self.calendar_position(day_index, *last)
        canvas.event_generate("<Button-1>", **start)
        canvas.event_generate("<B1-Motion>", **end)
        self.root.update()
        self.assertTrue(canvas.find_withtag("drag-preview"))
        canvas.event_generate("<ButtonRelease-1>", **end)
        self.root.update()
        self.assertFalse(canvas.find_withtag("drag-preview"))

    def test_drag_creates_a_persistent_locked_task(self):
        WORK.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=WORK) as location:
            path = Path(location) / "drag.sqlite3"
            self.app.store = Store(path)
            button(self.root, "Planner").invoke()
            self.root.update()
            self.app.calendar.canvas.yview_moveto(15 / 24)
            count = len(self.app.data["tasks"])

            self.drag(1, (16, 44), (16, 2))
            button(self.editor(), "Cancel").invoke()
            self.assertEqual(len(self.app.data["tasks"]), count)
            self.assertFalse(path.exists())

            self.drag(1, (16, 44), (16, 2))
            form = self.editor()
            entries = [entry for entry in children(form, ttk.Entry) if not isinstance(entry, ttk.Combobox)]
            entries[0].insert(0, "Write presentation notes")
            self.assertEqual(entries[1].get(), "2026-12-07")
            self.assertEqual(entries[2].get(), "45")
            self.assertEqual(children(form, ttk.Combobox)[0].get(), "Personal (no project)")
            button(form, "Schedule task").invoke()
            self.assertEqual(self.app.view, "planner")
            self.assertEqual(len(self.app.data["tasks"]), count + 1)
            task = self.app.data["tasks"][-1]
            self.assertEqual(task["project"], "")
            start = datetime.combine(NOW.date() + timedelta(days=1), time(16))
            lock = {"task": task["id"], "start": stamp(start),
                    "end": stamp(start + timedelta(minutes=45))}
            saved = Store(path).load()
            self.assertEqual(saved["tasks"][-1], task)
            self.assertEqual(saved["locks"], [lock])
            button(self.root, "Generate plan").invoke()
            self.assertIn({**lock, "locked": True}, self.app.plan["blocks"])
            previous_scheduled = self.app.plan["scheduled"]
            self.drag(2, (17, 0), (17, 30))
            form = self.editor()
            children(form, ttk.Entry)[0].insert(0, "Practice the demo")
            children(form, ttk.Combobox)[0].current(2)
            button(form, "Schedule task").invoke()
            self.assertEqual(self.app.plan["scheduled"], previous_scheduled + 30)
            self.assertEqual(self.app.data["tasks"][-1]["project"], self.app.data["projects"][1]["id"])
            self.assertIn({**lock, "locked": True}, self.app.plan["blocks"])

    def test_drag_rejects_conflicts_and_existing_blocks_still_open(self):
        button(self.root, "Planner").invoke()
        self.root.update()
        calendar = self.app.calendar.canvas
        calendar.yview_moveto(15 / 24)
        self.drag(1, (16, 45), (17, 15))
        self.assertIn("overlap", self.app.status.cget("text"))
        self.assertFalse(children(self.root, Editor))
        self.drag(1, (15, 45), (16, 15))
        self.assertIn("available hours", self.app.status.cget("text"))
        self.assertFalse(children(self.root, Editor))
        point = self.calendar_position(1, 17, 15)
        calendar.event_generate("<Button-1>", **point)
        calendar.event_generate("<ButtonRelease-1>", **point)
        self.root.update()
        self.assertTrue(self.app.selected_block[0])
        self.assertIsNotNone(button(self.root, "Edit busy time"))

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
