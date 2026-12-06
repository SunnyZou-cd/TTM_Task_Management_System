"""Tkinter controller for the task list and weekly plan."""

from copy import deepcopy
from datetime import date, datetime, time, timedelta
import sqlite3
import tkinter as tk
from tkinter import messagebox, ttk
from uuid import uuid4

from calendar_view import CalendarView
from dialogs import Editor
from planner import DAYS, WEEKDAYS, build_plan, clock, in_hours, minutes_between, parse_hours, stamp, timestamp
from storage import validate
from style import BLUE, GREEN, INK, INSPECTOR, LINE, MUTED, PAPER, SIDEBAR, WARNING, setup
from tasks import (PRIORITIES, STATUSES, TEMPLATES, add_project, change_task,
                   delete_task, make_task, parse_due, visible_tasks)

VIEWS = {
    "today": "Today", "upcoming": "Upcoming", "all": "All tasks",
    "done": "Completed", "planner": "Planner",
}
EMPTY = {
    "today": "Tasks due today or overdue show here.",
    "upcoming": "Tasks due in the next seven days show here.",
    "all": "Add a task or start with a project template.",
    "done": "Tasks you mark as done show here.",
}
PLANNER_HINT = "Drag over open hours to schedule a task. Select an existing block for details."


class TaskManager:
    def __init__(self, root, data, store=None, demo=False, now=None):
        self.root = root
        self.data = data
        self.store = store
        self.demo = demo
        self.now = now or datetime.now
        self.view = "all" if demo else "today"
        self.plan = None
        self.selected = None
        self.selected_block = None
        self.planner_shown = False
        self.fonts = setup(root)
        self.query = tk.StringVar(root)
        root.title("TTM Personal Task Manager")
        root.configure(bg=PAPER)
        root.geometry("1200x750")
        root.minsize(920, 650)
        root.bind("<Control-n>", lambda event: self.edit_task())
        root.bind("<Control-f>", lambda event: self.focus_search())
        self.build()
        self.refresh()

    def today(self):
        return self.now().date()

    def label(self, parent, text, font="body", fg=INK, bg=None, **options):
        return tk.Label(parent, text=text, bg=bg or parent.cget("bg"), fg=fg,
                        font=self.fonts[font], anchor="w", justify="left", **options)

    def build(self):
        shell = tk.Frame(self.root, bg=PAPER)
        shell.pack(fill="both", expand=True)
        shell.grid_rowconfigure(0, weight=1)
        shell.grid_columnconfigure(2, weight=1)

        sidebar = tk.Frame(shell, bg=SIDEBAR, width=204, padx=16, pady=19)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(5, weight=1)
        self.label(sidebar, "TTM", "brand").grid(row=0, column=0, sticky="w", padx=10, pady=(1, 21))
        self.nav = tk.Frame(sidebar, bg=SIDEBAR)
        self.nav.grid(row=1, column=0, sticky="ew")
        tk.Frame(sidebar, bg=LINE, height=1).grid(row=2, column=0, sticky="ew", pady=(16, 13))
        self.label(sidebar, "Projects", "strong", MUTED).grid(row=3, column=0, sticky="w", padx=10)
        project_area = tk.Frame(sidebar, bg=SIDEBAR)
        project_area.grid(row=5, column=0, sticky="nsew", pady=(4, 5))
        project_area.grid_rowconfigure(0, weight=1)
        project_area.grid_columnconfigure(0, weight=1)
        self.project_canvas = tk.Canvas(project_area, bg=SIDEBAR, highlightthickness=0, width=135)
        self.project_canvas.grid(row=0, column=0, sticky="nsew")
        project_scroll = ttk.Scrollbar(project_area, command=self.project_canvas.yview)
        self.project_canvas.configure(yscrollcommand=project_scroll.set)
        self.projects = tk.Frame(self.project_canvas, bg=SIDEBAR)
        project_window = self.project_canvas.create_window(0, 0, anchor="nw", window=self.projects)

        def project_height(event=None):
            self.project_canvas.configure(scrollregion=self.project_canvas.bbox("all"))
            if self.projects.winfo_reqheight() > self.project_canvas.winfo_height():
                project_scroll.grid(row=0, column=1, sticky="ns")
            else:
                project_scroll.grid_remove()

        self.projects.bind("<Configure>", project_height)
        self.project_canvas.bind("<Configure>", lambda event: (
            self.project_canvas.itemconfigure(project_window, width=event.width), project_height()))
        ttk.Button(sidebar, text="New project", command=self.new_project,
                   style="Quiet.TButton").grid(row=4, column=0, sticky="ew", pady=(2, 0))
        self.label(sidebar, "Demo workspace" if self.demo else "Local workspace", "small", MUTED).grid(
            row=6, column=0, sticky="w", padx=10, pady=(8, 0))
        tk.Frame(shell, bg=LINE, width=1).grid(row=0, column=1, sticky="ns")

        self.content = tk.Frame(shell, bg=PAPER)
        self.content.grid(row=0, column=2, sticky="nsew")
        self.header = tk.Frame(self.content, bg=PAPER, padx=25, pady=15)
        self.header.pack(fill="x")
        self.header_title = self.label(self.header, "", "title")
        self.header_title.pack(side="left")
        self.actions = tk.Frame(self.header, bg=PAPER)
        self.actions.pack(side="right")
        self.header.bind("<Configure>", lambda event: self.fit_header())
        tk.Frame(self.content, bg=LINE, height=1).pack(fill="x")

        self.body = tk.Frame(self.content, bg=PAPER)
        self.body.pack(fill="both", expand=True)
        self.body.grid_columnconfigure(0, weight=1)
        self.body.grid_rowconfigure(0, weight=1)
        self.main = tk.Frame(self.body, bg=PAPER)
        self.main.grid(row=0, column=0, sticky="nsew")
        tk.Frame(self.body, bg=LINE, width=1).grid(row=0, column=1, sticky="ns")
        self.inspector = tk.Frame(self.body, bg=INSPECTOR, width=265)
        self.inspector.grid(row=0, column=2, sticky="ns")
        self.inspector.pack_propagate(False)
        self.build_list()
        self.calendar = CalendarView(self.main, self.fonts, self.select_block,
                                     self.create_in_planner, self.slot_error, self.planner_hint)

        self.status = self.label(self.content, "", "small", MUTED, padx=25, pady=6)
        tk.Frame(self.content, bg=LINE, height=1).pack(fill="x")
        self.status.pack(fill="x")
        self.query.trace_add("write", lambda *args: self.refresh_list() if self.view != "planner" else None)

    def build_list(self):
        self.list_frame = tk.Frame(self.main, bg=PAPER)
        self.list_top = tk.Frame(self.list_frame, bg=PAPER, padx=23, pady=11)
        self.list_top.pack(fill="x")
        self.list_label = self.label(self.list_top, "", "strong", MUTED)
        self.list_label.pack(side="left")
        self.search = ttk.Entry(self.list_top, textvariable=self.query, width=18)
        self.search.pack(side="right")
        self.label(self.list_top, "Search", "small", MUTED).pack(side="right", padx=(0, 7))
        self.search.bind("<Escape>", lambda event: self.query.set(""))
        inner = tk.Frame(self.list_frame, bg=PAPER)
        inner.pack(fill="both", expand=True, padx=(23, 18), pady=(0, 10))
        self.tree = ttk.Treeview(inner, columns=("title", "project", "due", "status"),
                                 show="headings", selectmode="browse")
        for name, title, width, minimum in (
            ("title", "Task", 225, 110), ("project", "Project", 110, 75),
            ("due", "Due", 82, 66), ("status", "Status", 89, 72),
        ):
            self.tree.heading(name, text=title, anchor="w")
            self.tree.column(name, anchor="w", width=width, minwidth=minimum,
                             stretch=False)
        self.tree.tag_configure("alternate", background="#F6F8FB")
        self.tree.tag_configure("overdue", foreground=WARNING)
        self.tree.tag_configure("done", foreground=MUTED)
        scrollbar = ttk.Scrollbar(inner, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_task_selection)
        self.tree.bind("<Double-1>", self.open_selected)
        self.tree.bind("<Return>", self.open_selected)
        self.tree.bind("<Configure>", lambda event: self.tree.after_idle(self.fit_task_cells))

    def focus_search(self):
        if self.view == "planner":
            self.switch("all")
        self.search.focus_set()
        self.search.select_range(0, "end")
        return "break"

    def switch(self, view):
        self.calendar.cancel_drag()
        self.view = view
        self.selected = None
        self.selected_block = None
        self.query.set("")
        self.refresh()

    def lookup(self, collection, key):
        return next((item for item in self.data[collection] if item["id"] == key), None)

    def refresh(self):
        for widget in self.nav.winfo_children() + self.projects.winfo_children() + self.actions.winfo_children():
            widget.destroy()
        for key, title in VIEWS.items():
            self.nav_button(self.nav, key, title)
        for project in self.data["projects"]:
            self.nav_button(self.projects, "project:" + project["id"], project["name"])
        project = self.lookup("projects", self.view[8:]) if self.view.startswith("project:") else None
        title = project["name"] if project else VIEWS[self.view]
        self.current_title = title
        self.fit_header()
        if self.view == "planner":
            self.list_frame.pack_forget()
            self.calendar.pack(fill="both", expand=True, padx=(12, 14), pady=(9, 4))
            ttk.Button(self.actions, text="Availability", command=self.edit_availability).pack(side="left", padx=4)
            ttk.Button(self.actions, text="Busy time", command=self.edit_busy).pack(side="left", padx=4)
            ttk.Button(self.actions, text="Generate plan", style="Primary.TButton",
                       command=self.generate).pack(side="left", padx=(4, 0))
            self.calendar.show(self.today(), self.data, self.plan, self.selected_block,
                               jump=not self.planner_shown)
            self.planner_shown = True
            self.show_plan_detail()
            self.planner_hint()
        else:
            self.planner_shown = False
            self.calendar.pack_forget()
            self.list_frame.pack(fill="both", expand=True)
            ttk.Button(self.actions, text="New task", style="Primary.TButton",
                       command=self.edit_task).pack()
            self.refresh_list()

    def fit_header(self):
        if hasattr(self, "current_title"):
            space = max(145, self.header.winfo_width() - self.actions.winfo_reqwidth() - 62)
            self.header_title.configure(text=CalendarView.fit(self.current_title, space, self.fonts["title"]))

    def nav_button(self, frame, key, text):
        style = "NavSelected.TButton" if key == self.view else "Quiet.TButton"
        caption = CalendarView.fit(text, 137, self.fonts["strong"])
        ttk.Button(frame, text=caption, style=style, command=lambda: self.switch(key)).pack(
            fill="x", pady=(0, 3))

    def refresh_list(self):
        today = self.today()
        rows = visible_tasks(self.data, self.view, self.query.get(), today)
        self.tree.delete(*self.tree.get_children())
        projects = {project["id"]: project["name"] for project in self.data["projects"]}
        for index, task in enumerate(rows):
            due = parse_due(task["due"])
            tags = ["alternate"] if index % 2 else []
            if task["status"] == "Done":
                tags.append("done")
            elif due and due < today:
                tags.append("overdue")
            self.tree.insert("", "end", iid=task["id"], tags=tags, values=(
                task["title"], projects.get(task["project"], "Personal"),
                due.strftime("%b %d").replace(" 0", " ") if due else "", task["status"],
            ))
        if self.selected and self.tree.exists(self.selected):
            self.tree.selection_set(self.selected)
            self.tree.see(self.selected)
        else:
            self.selected = None
        self.fit_task_cells()
        label = today.strftime("%A, %B %d").replace(" 0", " ") if self.view == "today" else "Tasks"
        self.list_label.configure(text=label)
        count = len(rows)
        if count:
            self.status.configure(text=f"{count} task{'s' if count != 1 else ''}")
        elif self.query.get().strip():
            self.status.configure(text="No matching tasks.")
        else:
            self.status.configure(text=EMPTY.get(self.view, "Add a task to this project."))
        self.show_task_detail()

    def fit_task_cells(self):
        if not self.tree.winfo_exists():
            return
        available = self.tree.winfo_width() - 4
        if available >= 360:
            project = min(148, max(76, available * 22 // 100))
            due = min(90, max(66, available * 16 // 100))
            status = min(105, max(81, available * 19 // 100))
            for field, width in (("title", available - project - due - status),
                                 ("project", project), ("due", due), ("status", status)):
                if self.tree.column(field, "width") != width:
                    self.tree.column(field, width=width)
        tasks = {task["id"]: task for task in self.data["tasks"]}
        projects = {project["id"]: project["name"] for project in self.data["projects"]}
        widths = {field: self.tree.column(field, "width") - 10 for field in ("title", "project")}
        for key in self.tree.get_children():
            task = tasks.get(key)
            if task is None:
                continue
            for field, value in (("title", task["title"]),
                                 ("project", projects.get(task["project"], "Personal"))):
                fitted = CalendarView.fit(value, widths[field], self.fonts["body"])
                if self.tree.set(key, field) != fitted:
                    self.tree.set(key, field, fitted)

    def on_task_selection(self, event):
        selection = self.tree.selection()
        self.selected = selection[0] if selection else None
        if self.view != "planner":
            self.show_task_detail()

    def open_selected(self, event):
        if event.type == tk.EventType.ButtonPress and not self.tree.identify_row(event.y):
            return
        selection = self.tree.selection()
        if selection:
            self.edit_task(self.lookup("tasks", selection[0]))

    def panel(self, title):
        for widget in self.inspector.winfo_children():
            widget.destroy()
        body = tk.Frame(self.inspector, bg=INSPECTOR, padx=17, pady=18)
        body.pack(fill="both", expand=True)
        self.label(body, title, "section").pack(fill="x", pady=(0, 13))
        return body

    def show_task_detail(self):
        body = self.panel("Task details")
        task = self.lookup("tasks", self.selected)
        if not task:
            self.label(body, "Select a task to see its deadline, status, and notes.", fg=MUTED,
                       wraplength=224).pack(fill="x")
            return
        project = self.lookup("projects", task["project"])
        group = project["name"] if project else "Personal"
        color = project["color"] if project else MUTED
        self.label(body, group, "small", color, wraplength=224).pack(fill="x")
        self.label(body, task["title"], "section", wraplength=224).pack(fill="x", pady=(4, 13))
        due = parse_due(task["due"])
        estimate = f'{task["minutes"]} min' if task["minutes"] else "No estimate"
        for name, value in (("Status", task["status"]), ("Due", due.isoformat() if due else "No deadline"),
                            ("Priority", task["priority"]), ("Estimate", estimate)):
            row = tk.Frame(body, bg=INSPECTOR)
            row.pack(fill="x", pady=4)
            self.label(row, name, "small", MUTED).pack(side="left")
            self.label(row, value, "strong").pack(side="right")
        tk.Frame(body, bg=LINE, height=1).pack(fill="x", pady=13)
        notes = task["notes"].strip()
        if notes:
            preview = notes if len(notes) <= 390 else notes[:389] + "…"
            self.label(body, preview, fg=MUTED, wraplength=224).pack(fill="x", pady=(0, 14))
        ttk.Button(body, text="Edit task", command=lambda: self.edit_task(task)).pack(fill="x", pady=3)
        done = task["status"] == "Done"
        ttk.Button(body, text="Reopen" if done else "Mark done",
                   command=lambda: self.set_task_status(task, "To do" if done else "Done")).pack(fill="x", pady=3)
        ttk.Button(body, text="Delete task", command=lambda: self.remove_task(task)).pack(fill="x", pady=3)

    def commit(self, data):
        now = self.now()
        data["locks"] = [block for block in data["locks"] if timestamp(block["end"]) > now]
        validate(data, now)
        if self.store:
            self.store.save(data)
        self.data = data
        self.plan = None
        self.selected_block = None

    def new_project(self):
        form = Editor(self.root, "New project", self.fonts)
        name, _ = form.field("Project name")
        template, picker = form.field("Template", "Course study", list(TEMPLATES))
        caption = self.label(form.body, TEMPLATES[template.get()][0], "small", MUTED, wraplength=330)
        caption.grid(row=form.row, column=1, sticky="w", pady=6)
        form.row += 1
        picker.bind("<<ComboboxSelected>>", lambda event: caption.configure(text=TEMPLATES[template.get()][0]))

        def submit():
            data = deepcopy(self.data)
            project = add_project(data, template.get(), name.get(), self.today())
            self.commit(data)
            self.switch("project:" + project["id"])

        form.finish(submit, "Create project")

    def edit_task(self, task=None, slot=None):
        form = Editor(self.root, "Edit task" if task else "New task", self.fonts)
        project_id = self.view[8:] if self.view.startswith("project:") else ""
        if slot:
            start, end = slot
            record = make_task("", due=start.date().isoformat(), minutes=minutes_between(start, end))
            form.hint(f"{start:%a, %b %d}  ·  {start:%H:%M}–{end:%H:%M}  ·  "
                      f'{record["minutes"]} min. This time will be locked.')
        else:
            record = task or make_task("", project_id)
        title, _ = form.field("Title", record["title"])
        projects = self.data["projects"]
        project_keys = [""] + [project["id"] for project in projects]
        _, project = form.field("Project", choices=["Personal (no project)"] +
                                [item["name"] for item in projects])
        project.current(project_keys.index(record["project"]))
        due, _ = form.field("Due date", record["due"])
        estimate, duration = form.field("Estimated minutes", str(record["minutes"]) if record["minutes"] else "")
        priority, _ = form.field("Priority", record["priority"], PRIORITIES)
        if slot:
            duration.state(["readonly"])
            form.hint("Due date uses YYYY-MM-DD.")
        else:
            status, _ = form.field("Status", record["status"], STATUSES)
            form.hint("Due date uses YYYY-MM-DD. Leave the estimate blank for a task you want to track without scheduling.")
        notes = form.notes(record["notes"])

        def submit():
            try:
                minutes = int(estimate.get().strip()) if estimate.get().strip() else 0
            except ValueError as exc:
                raise ValueError("Estimated minutes must be a whole number.") from exc
            project_index = project.current()
            if project_index < 0:
                raise ValueError("Choose a project or Personal (no project).")
            updated = {**record, "title": title.get().strip(), "project": project_keys[project_index],
                       "due": due.get().strip(), "minutes": minutes, "priority": priority.get(),
                       "status": record["status"] if slot else status.get(),
                       "notes": notes.get("1.0", "end-1c")}
            data = deepcopy(self.data)
            change_task(data, updated)
            if slot:
                self.save_scheduled_task(data, updated, start, end)
                return
            self.commit(data)
            if self.view == "planner" or (task is None and self.view in ("today", "upcoming", "done")):
                self.switch("all")
            self.selected = updated["id"]
            self.refresh()

        action = "Schedule task" if slot else ("Save task" if task else "Add task")
        form.finish(submit, action)

    def task_action(self, data):
        try:
            self.commit(data)
        except (ValueError, OSError, sqlite3.Error) as exc:
            messagebox.showerror("Update task", str(exc), parent=self.root)
            return
        self.refresh()

    def set_task_status(self, task, status):
        data = deepcopy(self.data)
        change_task(data, {**task, "status": status})
        self.task_action(data)

    def remove_task(self, task):
        if messagebox.askyesno("Delete task", f'Delete “{task["title"]}”?', parent=self.root):
            data = deepcopy(self.data)
            delete_task(data, task["id"])
            self.task_action(data)

    def edit_availability(self):
        form = Editor(self.root, "Weekly availability", self.fonts)
        form.hint("Enter the hours when tasks may be scheduled. Use HH:MM-HH:MM, "
                  "separate ranges with commas, and leave unavailable days blank.")
        hours = []
        for weekday, periods in zip(WEEKDAYS, self.data["availability"]):
            value = ", ".join(f"{clock(start)}-{clock(end)}" for start, end in periods)
            entry, _ = form.field(weekday, value)
            hours.append(entry)

        def submit():
            data = deepcopy(self.data)
            periods = []
            for weekday, item in zip(WEEKDAYS, hours):
                try:
                    periods.append(parse_hours(item.get()))
                except ValueError as exc:
                    raise ValueError(f"{weekday}: {exc}") from exc
            data["availability"] = periods
            self.commit(data)
            self.refresh()

        form.finish(submit)

    def edit_busy(self, event=None):
        form = Editor(self.root, "Edit busy time" if event else "Add busy time", self.fonts)
        tomorrow = self.today() + timedelta(days=1)
        start_default = stamp(datetime.combine(tomorrow, time(17))).replace("T", " ")
        end_default = stamp(datetime.combine(tomorrow, time(17, 30))).replace("T", " ")
        title, _ = form.field("Title", event["title"] if event else "")
        start, _ = form.field("Start", event["start"].replace("T", " ") if event else start_default)
        end, _ = form.field("End", event["end"].replace("T", " ") if event else end_default)
        form.hint("Enter local dates and times as YYYY-MM-DD HH:MM.")

        def submit():
            data = deepcopy(self.data)
            key = event["id"] if event else uuid4().hex
            item = {"id": key, "title": title.get().strip(),
                    "start": stamp(timestamp(start.get().strip().replace(" ", "T"))),
                    "end": stamp(timestamp(end.get().strip().replace(" ", "T")))}
            data["busy"] = [old for old in data["busy"] if old["id"] != key] + [item]
            self.commit(data)
            self.refresh()

        form.finish(submit)

    def delete_busy(self, event):
        if not messagebox.askyesno("Remove busy time", f'Remove “{event["title"]}”?',
                                   parent=self.root):
            return
        data = deepcopy(self.data)
        data["busy"] = [item for item in data["busy"] if item["id"] != event["id"]]
        self.task_action(data)

    def generate(self, jump=True):
        self.plan = build_plan(self.data, self.now())
        self.calendar.show(self.today(), self.data, self.plan, self.selected_block, jump)
        self.show_plan_detail()
        self.planner_hint()

    def planner_hint(self, text=""):
        self.status.configure(text=text or PLANNER_HINT)

    def slot_error(self, start, end):
        if start < self.now():
            return "Choose a time that has not started."
        if not in_hours(self.data["availability"], start, end):
            return "Drag within your available hours."
        blocks = self.plan["blocks"] if self.plan else self.data["locks"]
        for block in self.data["busy"] + blocks:
            if start < timestamp(block["end"]) and timestamp(block["start"]) < end:
                return "Choose an open time that does not overlap another block."
        return ""

    def create_in_planner(self, start, end):
        self.edit_task(slot=(start, end))

    def save_scheduled_task(self, data, task, start, end):
        error = self.slot_error(start, end)
        if error:
            raise ValueError(error)
        due = parse_due(task["due"])
        if due is not None and due < start.date():
            raise ValueError("The due date must be on or after the scheduled day.")
        data["locks"].append({"task": task["id"], "start": stamp(start), "end": stamp(end)})
        had_plan = self.plan is not None
        self.commit(data)
        self.selected_block = (False, stamp(start), task["id"])
        if had_plan:
            self.generate(jump=False)
        else:
            self.refresh()
        self.planner_hint(f"Task scheduled and locked from {start:%H:%M} to {end:%H:%M}.")

    def select_block(self, busy, item):
        self.selected_block = (busy, item["start"], item.get("id", item.get("task")))
        self.calendar.show(self.today(), self.data, self.plan, self.selected_block)
        self.show_plan_detail()

    def toggle_lock(self, block):
        lock = {name: block[name] for name in ("task", "start", "end")}
        data = deepcopy(self.data)
        if block["locked"]:
            data["locks"].remove(lock)
        elif timestamp(block["start"]) >= self.now():
            data["locks"].append(lock)
        else:
            messagebox.showerror("Lock block", "Choose a block that has not started.", parent=self.root)
            return
        try:
            self.commit(data)
        except (ValueError, OSError, sqlite3.Error) as exc:
            messagebox.showerror("Update locked block", str(exc), parent=self.root)
            return
        self.selected_block = (False, lock["start"], lock["task"])
        self.generate(jump=False)

    def calendar_items(self):
        start = datetime.combine(self.today(), time())
        end = start + timedelta(days=DAYS)
        items = [(True, item) for item in self.data["busy"]
                 if timestamp(item["start"]) < end and start < timestamp(item["end"])]
        blocks = self.plan["blocks"] if self.plan else [
            {**lock, "locked": True} for lock in self.data["locks"]
            if timestamp(lock["start"]) < end and start < timestamp(lock["end"])
        ]
        items.extend((False, block) for block in blocks)
        return sorted(items, key=lambda entry: entry[1]["start"])

    def show_plan_detail(self):
        body = self.panel("Plan summary")
        names = {task["id"]: task["title"] for task in self.data["tasks"]}
        if self.plan:
            scheduled = self.plan["scheduled"]
            missing = sum(item["minutes"] for item in self.plan["unplaced"])
            self.label(body, f"{scheduled} min scheduled", "strong", GREEN).pack(fill="x")
            self.label(body, f"{missing} min still to place", "strong", WARNING if missing else MUTED).pack(
                fill="x", pady=(3, 8))
            if missing:
                self.show_gaps(body, self.plan["unplaced"], names)
        else:
            self.label(body, "Generate a plan to place estimated tasks in your available hours.",
                       fg=MUTED, wraplength=224).pack(fill="x", pady=(0, 9))
        tk.Frame(body, bg=LINE, height=1).pack(fill="x", pady=11)
        self.label(body, "Calendar items", "strong").pack(fill="x", pady=(0, 4))
        items = self.calendar_items()
        options = []
        selected_index = None
        for index, (busy, item) in enumerate(items):
            key = (busy, item["start"], item.get("id", item.get("task")))
            title = item["title"] if busy else names[item["task"]]
            moment = timestamp(item["start"]).strftime("%a %H:%M")
            options.append(f"{moment}  {title}")
            if key == self.selected_block:
                selected_index = index
        if not items:
            self.label(body, "No events or planned blocks this week.", "small", MUTED,
                       wraplength=224).pack(fill="x")
            return
        selector = ttk.Combobox(body, values=options, state="readonly", width=23)
        selector.pack(fill="x")
        if selected_index is None:
            selector.set("Select a calendar item")
        else:
            selector.current(selected_index)
        selector.bind("<<ComboboxSelected>>", lambda event: self.select_block(*items[selector.current()]))
        if selected_index is not None:
            busy, item = items[selected_index]
            self.show_calendar_item(body, busy, item, names)

    def show_gaps(self, body, gaps, names):
        box = tk.Frame(body, bg=INSPECTOR)
        box.pack(fill="x")
        items = tk.Listbox(box, height=min(4, len(gaps)), bg=PAPER, fg=INK, relief="flat",
                           highlightthickness=1, highlightbackground=LINE, highlightcolor=BLUE,
                           selectbackground="#E5EFFC", selectforeground=INK, exportselection=False,
                           font=self.fonts["small"], activestyle="none")
        scroll = ttk.Scrollbar(box, orient="vertical", command=items.yview)
        items.configure(yscrollcommand=scroll.set)
        if len(gaps) > 4:
            scroll.pack(side="right", fill="y")
        items.pack(side="left", fill="x", expand=True)
        message = self.label(body, "", "small", WARNING, wraplength=223)
        message.pack(fill="x", pady=(4, 0))
        for item in gaps:
            gap = f'{item["minutes"]} min · {names[item["task"]]}'
            items.insert("end", CalendarView.fit(gap, 198, self.fonts["small"]))

        def show_reason(event=None):
            selected = items.curselection()
            if selected:
                item = gaps[selected[0]]
                message.configure(text=f'{names[item["task"]]} · {item["reason"]}')

        items.selection_set(0)
        items.bind("<<ListboxSelect>>", show_reason)
        show_reason()

    def show_calendar_item(self, body, busy, item, names):
        title = item["title"] if busy else names[item["task"]]
        type_name = "Busy" if busy else ("Locked" if item["locked"] else "Planned")
        start, end = timestamp(item["start"]), timestamp(item["end"])
        when = f'{start.strftime("%a %H:%M")} – {end.strftime("%H:%M")}'
        if start.date() != end.date():
            when = f'{start.strftime("%a %H:%M")} – {end.strftime("%a %H:%M")}'
        self.label(body, title, "strong", wraplength=220).pack(fill="x", pady=(8, 2))
        self.label(body, f"{type_name} · {when}", "small", MUTED, wraplength=220).pack(fill="x")
        if busy:
            ttk.Button(body, text="Edit busy time", command=lambda: self.edit_busy(item)).pack(
                fill="x", pady=(6, 3))
            ttk.Button(body, text="Remove busy time", command=lambda: self.delete_busy(item)).pack(fill="x")
        else:
            duration = minutes_between(start, end)
            self.label(body, f"{duration} min", "small", MUTED).pack(fill="x")
            text = "Unlock block" if item["locked"] else "Lock block"
            state = "normal" if item["locked"] or start >= self.now() else "disabled"
            ttk.Button(body, text=text, state=state, command=lambda: self.toggle_lock(item)).pack(
                fill="x", pady=(6, 0))
