"""A seven-day timeline for availability, busy time, and generated blocks."""

from datetime import datetime, time, timedelta
import tkinter as tk
from tkinter import ttk

from planner import DAYS, clock, timestamp
from style import BLUE, BLUE_WASH, INK, INSPECTOR, LINE, MUTED, PAPER


class CalendarView(tk.Frame):
    HOUR_HEIGHT = 69
    GUTTER = 57

    def __init__(self, parent, fonts, select):
        super().__init__(parent, bg=PAPER)
        self.fonts = fonts
        self.select = select
        self.day = None
        self.header = tk.Canvas(self, bg=PAPER, height=47, highlightthickness=0)
        self.header.grid(row=0, column=0, sticky="ew")
        self.canvas = tk.Canvas(self, bg=PAPER, highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        scroll.grid(row=1, column=1, sticky="ns")
        self.canvas.configure(yscrollcommand=scroll.set)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self.canvas.bind("<Configure>", lambda event: self.draw())
        self.canvas.bind("<MouseWheel>", self.wheel)
        self.canvas.bind("<Button-4>", lambda event: self.canvas.yview_scroll(-3, "units"))
        self.canvas.bind("<Button-5>", lambda event: self.canvas.yview_scroll(3, "units"))

    def wheel(self, event):
        self.canvas.yview_scroll(-1 * int(event.delta / 120) * 3, "units")

    def show(self, day, data, plan, selected, jump=False):
        self.day = day
        self.data = data
        self.plan = plan
        self.selected = selected
        self.draw()
        if jump:
            blocks = plan["blocks"] if plan else []
            hour = timestamp(blocks[0]["start"]).hour if blocks else 16
            self.canvas.yview_moveto(max(0, hour - 1) / 24)

    def draw(self):
        if self.day is None:
            return
        self.header.delete("all")
        self.canvas.delete("all")
        width = self.canvas.winfo_width()
        if width <= self.GUTTER:
            return
        column = (width - self.GUTTER) / DAYS
        height = self.HOUR_HEIGHT * 24
        lines = []
        names = {task["id"]: task["title"] for task in self.data["tasks"]}
        for index in range(DAYS):
            day = self.day + timedelta(days=index)
            left = self.GUTTER + column * index
            right = left + column
            self.header.create_text((left + right) / 2, 13, text=day.strftime("%a").upper(),
                                    fill=MUTED, font=self.fonts["small"])
            self.header.create_text((left + right) / 2, 31, text=str(day.day),
                                    fill=BLUE if day == self.day else INK,
                                    font=self.fonts["strong"])
            self.canvas.create_rectangle(left, 0, right, height, fill=INSPECTOR, outline="")
            for start, end in self.data["availability"][day.weekday()]:
                self.canvas.create_rectangle(left, self.y(start), right, self.y(end),
                                             fill="#ECF5FC", outline="")
            lines.append(left)
        self.header.create_line(0, 46, width, 46, fill=LINE)
        for hour in range(24):
            y = self.y(hour * 60)
            self.canvas.create_line(self.GUTTER, y, width, y, fill=LINE)
            self.canvas.create_text(self.GUTTER - 10, y + 9, anchor="e", text=clock(hour * 60),
                                    fill=MUTED, font=self.fonts["small"])
        for left in lines:
            self.canvas.create_line(left, 0, left, height, fill=LINE)

        for event in self.data["busy"]:
            self.draw_block(event, event["title"], "Busy", "#E2E6ED", column)
        blocks = self.plan["blocks"] if self.plan else [
            {**lock, "locked": True} for lock in self.data["locks"]
        ]
        for block in blocks:
            locked = block["locked"]
            self.draw_block(block, names[block["task"]], "Locked" if locked else "Planned",
                            "#D8ECE5" if locked else BLUE_WASH, column)
        self.canvas.configure(scrollregion=(0, 0, width, height))

    def y(self, minute):
        return minute * self.HOUR_HEIGHT / 60

    def draw_block(self, item, title, kind, fill, column):
        start = timestamp(item["start"])
        end = timestamp(item["end"])
        selected = self.selected == (kind == "Busy", item["start"], item.get("id", item.get("task")))
        group = f"item-{len(self.canvas.find_all())}"
        for index in range(DAYS):
            day = self.day + timedelta(days=index)
            midnight = datetime.combine(day, time())
            day_end = midnight + timedelta(days=1)
            if end <= midnight or day_end <= start:
                continue
            top = self.y(max(0, (start - midnight).total_seconds() / 60)) + 1
            bottom = self.y(min(1440, (end - midnight).total_seconds() / 60)) - 1
            left = self.GUTTER + column * index + 2
            right = left + column - 4
            self.canvas.create_rectangle(left, top, right, max(top + 1, bottom), fill=fill,
                                         outline=BLUE if selected else "", tags=group)
            if bottom - top >= 16:
                short = self.fit(title, right - left - 10,
                                 self.fonts["strong"] if bottom - top >= 31 else self.fonts["small"])
                self.canvas.create_text(left + 5, top + 3, text=short, anchor="nw", fill=INK,
                                        font=self.fonts["strong"] if bottom - top >= 31 else
                                        self.fonts["small"], tags=group)
            if bottom - top >= 39:
                self.canvas.create_text(left + 5, top + 22, text=kind, anchor="nw", fill=MUTED,
                                        font=self.fonts["small"], tags=group)
        self.canvas.tag_bind(group, "<Button-1>", lambda event: self.select(kind == "Busy", item))

    @staticmethod
    def fit(text, width, font):
        if font.measure(text) <= width:
            return text
        while text and font.measure(text + "…") > width:
            text = text[:-1]
        return text + "…" if text else ""
