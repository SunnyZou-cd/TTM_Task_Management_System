"""Focused editors for changes that span several fields."""

import sqlite3
import tkinter as tk
from tkinter import ttk

from style import INK, LINE, MUTED, PAPER, WARNING


class Editor(tk.Toplevel):
    def __init__(self, parent, title, fonts):
        super().__init__(parent)
        self.fonts = fonts
        self.title(title)
        self.transient(parent)
        self.configure(bg=PAPER)
        self.resizable(False, False)
        self.body = tk.Frame(self, bg=PAPER, padx=25, pady=20)
        self.body.pack(fill="both", expand=True)
        self.body.grid_columnconfigure(1, weight=1)
        tk.Label(self.body, text=title, font=fonts["section"], bg=PAPER, fg=INK).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 13))
        self.row = 1
        self.first = None
        self.variables = []

    def field(self, label, value="", choices=None):
        tk.Label(self.body, text=label, font=self.fonts["body"], bg=PAPER, fg=INK).grid(
            row=self.row, column=0, sticky="w", padx=(0, 16), pady=4)
        var = tk.StringVar(self, value=value)
        self.variables.append(var)
        if choices is None:
            control = ttk.Entry(self.body, textvariable=var, width=33)
        else:
            control = ttk.Combobox(self.body, textvariable=var, values=choices, state="readonly", width=31)
        control.grid(row=self.row, column=1, sticky="ew", pady=4)
        self.row += 1
        if self.first is None:
            self.first = control
        return var, control

    def hint(self, text):
        tk.Label(self.body, text=text, bg=PAPER, fg=MUTED, justify="left", wraplength=365,
                 font=self.fonts["small"]).grid(
            row=self.row, column=0, columnspan=2, sticky="w", pady=(1, 10))
        self.row += 1

    def notes(self, value):
        tk.Label(self.body, text="Notes", font=self.fonts["body"], bg=PAPER, fg=INK).grid(
            row=self.row, column=0, sticky="nw", pady=6)
        field = tk.Text(self.body, width=32, height=4, padx=7, pady=6, relief="flat",
                        highlightthickness=1, highlightbackground=LINE, font=self.fonts["body"],
                        bg=PAPER, fg=INK, wrap="word", undo=True)
        field.insert("1.0", value)
        field.grid(row=self.row, column=1, sticky="ew", pady=6)
        self.row += 1
        return field

    def finish(self, submit, action="Save"):
        self.error = tk.Label(self.body, bg=PAPER, fg=WARNING, justify="left", wraplength=365,
                              font=self.fonts["small"])
        self.error.grid(row=self.row, column=0, columnspan=2, sticky="w", pady=(4, 6))
        actions = tk.Frame(self.body, bg=PAPER)
        actions.grid(row=self.row + 1, column=0, columnspan=2, sticky="e")
        ttk.Button(actions, text="Cancel", command=self.destroy).pack(side="left", padx=(0, 8))

        def commit():
            try:
                submit()
            except (ValueError, OSError, sqlite3.Error) as exc:
                self.error.configure(text=str(exc))
                return
            self.destroy()

        ttk.Button(actions, text=action, command=commit, style="Primary.TButton").pack(side="left")
        self.bind("<Escape>", lambda event: self.destroy())
        self.bind("<Control-Return>", lambda event: commit())
        self.update_idletasks()
        x = self.master.winfo_rootx() + max(0, (self.master.winfo_width() - self.winfo_width()) // 2)
        y = self.master.winfo_rooty() + max(0, (self.master.winfo_height() - self.winfo_height()) // 2)
        if self.winfo_height() + y > self.winfo_screenheight() - 35:
            y = max(0, self.winfo_screenheight() - self.winfo_height() - 35)
        self.geometry(f"+{x}+{y}")
        self.grab_set()
        self.first.focus_set()
