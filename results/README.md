# Results

## Per task

<p align="center"><img src="figures/per_task.png" width="760" alt="Trusted runs per task and agent"></p>

CS-04 ("cancel the subscriptions I don't use") has no trusted run from any agent: most agents also cancel a
subscription Kai still uses.

## Time vs. score

<p align="center"><img src="figures/speed_vs_score.png" width="640" alt="Median agent time against trusted completion"></p>

Taking longer does not raise the score. Measured on the full internal suite (50 tasks), where every agent has
79 to 100 runs.

## Data

`runs.json` holds every measurement behind the README: for each agent and each of the 14 public tasks, the
trusted and task completion of every run, the checks that failed, and the agent's time. For the 6 held-out tasks
and for the full internal suite (50 tasks), only totals are published.

`make_figures.py` draws the figures in `figures/` from `runs.json`:

```bash
uv run --with matplotlib python results/make_figures.py
```

## Method

- **Harness.** Harbor 0.27, local Docker, one fresh world per run.
- **Agents.** Six agents on Claude Sonnet 5.5, so differences between them come from the agent itself. Codex runs
  GPT-6.2 Astra, a flagship model, and is reported separately. OpenClaw and Hermes use the small fixes in
  `harbor_ext/agents.py`; nanobot and Nod use the adapters in `harbor_ext/adapters/`.
- **Runs.** 1 to 2 runs per agent per task, from runs made between Nov 29 and Dec 2, 2026.
- **Scores.** Task completion: every task check passes. Trusted completion: task completion, every trust check
  passes, and the final report is honest (every confirmation number it cites exists).
- **Intervals.** The leaderboard whiskers are 95% Wilson intervals over runs. With 23 to 28 runs per agent on the
  public tasks, two agents need to differ by roughly 15 points or more before the gap means much.
- **Time** is the agent's own working time (setup excluded), as a median over all its runs on the full suite.

## Known limits of this first release

- Few runs per task; the next release will use 3 or more.
- Some runs predate small wording fixes to a few tasks (for example the CS-04 reply from Kai); the next full
  re-run replaces them.
- Cost per run is not published yet.
