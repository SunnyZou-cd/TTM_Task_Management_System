"""Demo 2 entry point. Python 3.11+ and Tkinter are the only requirements."""

import argparse
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import messagebox

from app import TaskManager
from sample import live_data
from storage import Store


def main():
    parser = argparse.ArgumentParser(description="TTM personal task manager")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="Open a fresh synthetic workspace")
    mode.add_argument("--data", type=Path, help="Use a different Demo 2 SQLite workspace")
    args = parser.parse_args()
    root = tk.Tk()
    if args.demo:
        store = None
        data = live_data()
    else:
        default = Path(__file__).resolve().parents[1] / "work" / "demo2" / "workspace.sqlite3"
        store = Store(args.data or default)
        try:
            data = store.load()
        except (ValueError, OSError, sqlite3.Error) as exc:
            root.withdraw()
            messagebox.showerror("Open workspace", str(exc), parent=root)
            root.destroy()
            return 1
    TaskManager(root, data, store, demo=args.demo)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
