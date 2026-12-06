# Demo 1 · Academic Task Planner

Use Python 3.11 or later with Tkinter. From the `Demo1` folder, open a terminal and run:

```powershell
python demo1.py --demo
```

The window opens with four sample tasks and an evening class. Each launch prepares a fresh dated scenario under `work/demo1/recording-*/` in the parent directory. Run `python demo1.py` for your own empty workspace, saved to `work/demo1/workspace.json` when you choose **File → Save**.

## Recording outline

1. Show the task list and go to tomorrow on the day view. Point out the class from 7:00 to 7:30 p.m. Say: “Three one-hour assignments are due tomorrow evening. I want to see what fits around class.”
2. Click **Generate**. The planner jumps to the first study block. Show the 6:00–7:00 p.m. math block and the 7:30–8:30 p.m. Python lab block. Say: “The planner schedules these before their deadlines and leaves class time free.”
3. Point to the result showing **150 minutes scheduled and 60 minutes unscheduled**. The fourth task adds 30 minutes on the following day. Say: “Physics review still needs one hour. I can see that now, while I still have time to adjust the week.”
4. Close with a feedback question: “When the planner flags a conflict, what information would help you decide what to move?”

Start a new `--demo` session to reset the scenario for another take. The demo uses local computer time.
