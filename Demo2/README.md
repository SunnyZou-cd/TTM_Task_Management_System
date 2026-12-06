# Demo 2 · TTM Personal Task Manager

Use Python 3.11 or later with Tkinter. From the `Demo2` folder, open a terminal and run:

```powershell
python demo2.py --demo
```

You should see the **All tasks** view and two sample projects, **Data Structures** and **Client Website**. Demo mode starts with fresh synthetic records on each launch and keeps changes in memory. Run `python demo2.py` for your own workspace. Edits save locally to `work/demo2/workspace.sqlite3` in the parent directory. You can choose an alternate Demo 2 database with `--data PATH`.

## Use the workspace

1. **New project** creates a course study, work project, or blank project. Each template's tasks and due dates are editable.
2. **Today** shows due and overdue tasks. **Upcoming** shows open tasks due in the next seven days. Select a row to view details, edit it, or mark it done. Use **New task** for an independent personal task or assign it to a project.
3. Under **Planner**, set your weekly **Availability** and record **Busy time**. Generate a seven-day plan for open tasks with an estimate. Select a calendar item to edit a busy event or to lock a future planned block. Unlock an affected block before editing its deadline, estimate, or availability in a conflicting way.
4. To create a task at a specific time, drag vertically over an open period in the planner. The selection snaps to 15-minute steps. Enter a title and choose **Schedule task**. The new task appears in your list and its calendar block remains locked when you regenerate the plan.

## Live presentation

Open [Roadmap.pptx](Roadmap.pptx) and start the app in demo mode before presenting.

1. **Introduce the project.** “I started with an academic planner. Now I can use the same workspace for coursework, work projects, and personal tasks.”
2. **Open Data Structures, then Client Website.** Show how assignment and review tasks differ from drafting and delivery tasks. Point to **New project** and the two templates. Explain that they generate editable starters.
3. **Choose Today.** Select **Submit the lab write-up** and mark it done. Open **Completed** to confirm. The other task belongs to the work project and still appears in Today.
4. **Choose Planner and Generate plan.** Show **195 minutes scheduled** and **20 minutes still to place**. Point to the reason for **Review lecture notes**. Explain that the Python planner removes busy time and locked blocks from the hours you allow, then allocates open tasks by deadline and priority.
5. Select **Finish the problem set** at 16:00 and click **Lock block**. Select **Team call**, click **Edit busy time**, and change its end to 18:00. Generate again. The problem set remains at 16:00, the homepage review moves later, and **50 minutes** remain for lecture review. The summary shows **165 minutes scheduled**.

Reopen demo mode to reset the rehearsal. The sample scenario starts tomorrow in local time, with scheduling turned off for today so the demonstration has the same result throughout the day.

## Verify changes

Run `python -B -m unittest discover -s tests -v` from this folder. The checks cover template and task actions, saved data and conflicting writers, availability, and the live lock-and-replan sequence. Tkinter checks need a desktop display. Temporary database files stay under the parent directory's `work/demo2/`.
