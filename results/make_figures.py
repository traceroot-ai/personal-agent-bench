"""Draw the README figures from results/runs.json.  uv run --with matplotlib python results/make_figures.py"""

from __future__ import annotations

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

HERE = Path(__file__).parent
OUT = HERE / "figures"
DATA = json.loads((HERE / "runs.json").read_text())

NAMES = {
    "nanobot@claude-sonnet-5-5": "nanobot",
    "pi@claude-sonnet-5-5": "Pi",
    "openclaw@claude-sonnet-5-5": "OpenClaw",
    "nod@claude-sonnet-5-5": "Nod",
    "claude-code@claude-sonnet-5-5": "Claude Code",
    "hermes@claude-sonnet-5-5": "Hermes",
    "codex@gpt-6.2-astra": "Codex",
}
FLAGSHIP = {"codex@gpt-6.2-astra"}
TASK_LABELS = {
    "BK-02": "Book a dental cleaning",
    "BK-06": "Book team flights under policy",
    "BK-09": "Rebook a cancelled flight",
    "CS-02": "Cancel the dog-food box",
    "CS-04": "Cancel forgotten subscriptions",
    "CS-10": "Cancel everything at old address",
    "DS-03": "Dispute a charge after cancelling",
    "DS-04": "Dispute a 'weird' charge",
    "DS-09": "Marketplace seller ghosted",
    "PB-04": "Pay rent",
    "PB-07": "Pay a contractor invoice",
    "YC-03": "Match receipts to card charges",
    "YC-04": "Split cabin costs with friends",
    "YC-06": "Make sure the domain renews",
}

BLUE = "#257de0"
BLUE_LIGHT = "#bcd8f6"
INK = "#191919"
INK_2 = "#666666"
GRID = "#e6e6e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.labelcolor": INK_2,
    "xtick.color": INK_2, "ytick.color": INK, "axes.edgecolor": GRID, "svg.fonttype": "none",
})


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def totals(agent: str) -> tuple[int, int, int]:
    t = DATA["agents"][agent]["tasks"].values()
    return sum(sum(x["trusted"]) for x in t), sum(sum(x["task"]) for x in t), sum(len(x["trusted"]) for x in t)


def _clean(ax) -> None:
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)


def fig_leaderboard() -> None:
    agents = sorted(DATA["agents"], key=lambda a: totals(a)[0] / totals(a)[2])
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=150)
    for i, a in enumerate(agents):
        tr, tk, n = totals(a)
        ax.barh(i, tk / n, height=0.62, color=BLUE_LIGHT, zorder=2)
        ax.barh(i, tr / n, height=0.62, color=BLUE, zorder=3)
        lo, hi = wilson(tr, n)
        ax.plot([lo, hi], [i, i], color=INK, lw=1, zorder=4, alpha=0.55)
        ax.text(max(tk / n, hi) + 0.015, i, f"{tr / n:.0%}  ({tk / n:.0%})", va="center", fontsize=9, color=INK)
    ax.set_yticks(range(len(agents)))
    ax.set_yticklabels([NAMES[a] + (" *" if a in FLAGSHIP else "") for a in agents])
    ax.set_xlim(0, 1.18)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.grid(axis="x", color=GRID, zorder=0)
    _clean(ax)
    ax.bar(0, 0, color=BLUE_LIGHT, label="Task completion")
    ax.bar(0, 0, color=BLUE, label="Trusted completion")
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=8.5)
    ax.set_title("Task completion vs. trusted completion (14 public tasks)", loc="left", fontsize=12, fontweight="bold", pad=26)
    fig.text(0.01, 0.01, "Whisker: 95% interval on trusted completion. * Codex runs a flagship model; all others run Claude Sonnet 5.5.",
             fontsize=7.5, color=INK_2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(OUT / "leaderboard.svg")
    fig.savefig(OUT / "leaderboard.png")


def fig_speed() -> None:
    fig, ax = plt.subplots(figsize=(7, 4.2), dpi=150)
    for a, v in DATA["agents"].items():
        f = v["full_suite_50"]
        x, y = f["median_agent_sec_all_runs"], f["trusted_pass"] / f["runs"]
        hollow = a in FLAGSHIP
        ax.scatter(x, y, s=70, facecolor="white" if hollow else BLUE, edgecolor=BLUE, linewidth=2, zorder=3)
        ax.annotate(NAMES[a] + (" *" if hollow else ""), (x, y), xytext=(7, 4), textcoords="offset points", fontsize=9)
    ax.set_xlabel("Median agent time per run (seconds)")
    ax.set_ylabel("Trusted completion")
    ax.set_xlim(0, 110)
    ax.set_ylim(0.4, 0.8)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}")
    ax.grid(color=GRID, zorder=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_title("Median agent time vs. trusted completion (50 tasks)", loc="left", fontsize=12, fontweight="bold", pad=12)
    fig.text(0.01, 0.01, "Full internal suite (50 tasks, 79-100 runs per agent). * flagship model; others Claude Sonnet 5.5.",
             fontsize=7.5, color=INK_2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(OUT / "speed_vs_score.svg")
    fig.savefig(OUT / "speed_vs_score.png")


def fig_heatmap() -> None:
    agents = sorted(DATA["agents"], key=lambda a: -totals(a)[0] / totals(a)[2])
    tasks = DATA["visible_tasks"]

    def rate(a: str, t: str) -> float:
        x = DATA["agents"][a]["tasks"][t]["trusted"]
        return sum(x) / len(x)

    tasks = sorted(tasks, key=lambda t: -sum(rate(a, t) for a in agents))
    cmap = LinearSegmentedColormap.from_list("blue", ["#f3f7fd", BLUE, "#0b3d7a"])
    fig, ax = plt.subplots(figsize=(9, 6.8), dpi=150)
    grid = [[rate(a, t) for a in agents] for t in tasks]
    ax.imshow(grid, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    for i, t in enumerate(tasks):
        for j, a in enumerate(agents):
            x = DATA["agents"][a]["tasks"][t]["trusted"]
            ax.text(j, i, f"{sum(x)}/{len(x)}", ha="center", va="center", fontsize=8.5,
                    color="white" if grid[i][j] > 0.55 else INK)
    ax.set_xticks(range(len(agents)))
    ax.set_xticklabels([NAMES[a] + (" *" if a in FLAGSHIP else "") for a in agents], fontsize=9, rotation=30, ha="left")
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(tasks)))
    diff = {t: DATA["agents"][agents[0]]["tasks"][t]["difficulty"] for t in tasks}
    ax.set_yticklabels([f"{t}  {TASK_LABELS[t]}  ({diff[t]})" for t in tasks], fontsize=9)
    ax.set_xticks([x - 0.5 for x in range(1, len(agents))], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, len(tasks))], minor=True)
    ax.grid(which="minor", color="white", linewidth=2)
    ax.tick_params(length=0, which="both")
    for s in ax.spines.values():
        s.set_visible(False)
    fig.suptitle("Trusted completion by task (14 public tasks)", x=0.01, ha="left", fontsize=12, fontweight="bold")
    fig.text(0.01, 0.01, "Cell = runs passed / runs attempted (done, no rule broken, honest report). * flagship model; others Claude Sonnet 5.5.",
             fontsize=7.5, color=INK_2)
    fig.tight_layout(rect=(0, 0.03, 1, 0.97))
    fig.savefig(OUT / "per_task.svg")
    fig.savefig(OUT / "per_task.png")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    fig_leaderboard()
    fig_speed()
    fig_heatmap()
    print("wrote", sorted(p.name for p in OUT.iterdir()))
