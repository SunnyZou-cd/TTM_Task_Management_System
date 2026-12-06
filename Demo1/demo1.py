"""
Demo 1: graphical Python academic scheduling system.
Author: Sunny Zou
Date: 2026-11-13
"""

import argparse
from pathlib import Path
from tempfile import mkdtemp


DATA_DIR = Path(__file__).resolve().parents[1] / "work" / "demo1"


def main():
    parser = argparse.ArgumentParser(description="Academic Task Planner - course version")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--data", type=Path, help="Path to the course-version JSON file")
    mode.add_argument("--demo", action="store_true", help="Start with a fresh recording scenario")
    args = parser.parse_args()
    path = args.data or DATA_DIR / "workspace.json"
    if args.demo:
        from course_demo.sample import recording_data
        from course_demo.storage import save

        DATA_DIR.mkdir(parents=True, exist_ok=True)
        path = Path(mkdtemp(prefix="recording-", dir=DATA_DIR)) / "workspace.json"
        save(path, recording_data())
    from course_demo.ui import run
    return run(path)


if __name__ == "__main__":
    raise SystemExit(main())
