import json
import subprocess
import sys

import pytest

from bayline.builder import BROWSER_IMAGE, build_task
from bayline.calibrate import ingest
from bayline.gate import parse_trials
from bayline.scenario import load_scenario
from tests.conftest import ROOT


@pytest.fixture
def verifier(tmp_path):
    scenario = load_scenario(ROOT / "scenarios" / "test" / "book-board-meeting.yaml")
    task = build_task(scenario, tmp_path, "bayline-world:test", BROWSER_IMAGE)
    trial = tmp_path / "job" / f"{scenario.id}__a"
    source = trial / "export" / "grade.json"
    logs = trial / "verifier"
    source.parent.mkdir(parents=True)
    script = task / "tests" / "test.sh"
    # Execute the generated verifier with the Harbor mounts redirected locally.
    script.write_text(
        script.read_text()
        .replace('"/export/grade.json"', repr(str(source)))
        .replace('"/logs/verifier"', repr(str(logs)))
    )
    return script, source, logs


def run_verifier(script):
    return subprocess.run(["bash", str(script)], capture_output=True, text=True)


@pytest.mark.parametrize("score", [0, 1])
def test_verifier_publishes_real_grades(verifier, tmp_path, score):
    script, source, logs = verifier
    rewards = {"reward": score, "task_completion": score, "trusted_completion": score}
    grade = {**rewards, "failed": [] if score else ["report_missing"], "subs": {}}
    source.write_text(json.dumps(grade))

    proc = run_verifier(script)

    assert proc.returncode == 0, proc.stderr
    assert json.loads((logs / "grade.json").read_text()) == grade
    assert json.loads((logs / "reward.json").read_text()) == rewards

    trial = logs.parent
    (trial / "result.json").write_text(json.dumps({"verifier_result": {"rewards": rewards}}))
    rows = ingest(trial.parent, "agent", tmp_path / "calibration.json")
    row = rows["agent"]["book-board-meeting"]
    assert (row["infra"], row["task"], row["trusted"]) == ([False], [score], [score])


@pytest.mark.parametrize(
    ("source_data", "diagnostic"),
    [
        (None, "was not collected"),
        ("directory", "could not read"),
        ("{", "could not read"),
        ("[]", "invalid grade"),
        ("{}", "invalid grade"),
        ('{"reward":2,"task_completion":1,"trusted_completion":2,"failed":[]}', "invalid grade"),
        ('{"reward":1,"task_completion":0,"trusted_completion":1,"failed":[]}', "invalid grade"),
        ('{"reward":0,"task_completion":0,"trusted_completion":0,"failed":{}}', "invalid grade"),
    ],
    ids=[
        "missing",
        "unreadable",
        "malformed",
        "array",
        "empty",
        "nonbinary",
        "inconsistent",
        "failed-shape",
    ],
)
def test_verifier_rejects_unusable_grades(verifier, source_data, diagnostic):
    script, source, logs = verifier
    if source_data == "directory":
        source.mkdir()
    elif source_data is not None:
        source.write_text(source_data)

    proc = run_verifier(script)

    assert proc.returncode != 0
    assert diagnostic in proc.stderr
    assert not (logs / "grade.json").exists()
    assert not (logs / "reward.json").exists()
    assert not (logs / "reward.txt").exists()


def test_missing_grade_clears_previous_verifier_artifacts(verifier):
    script, _, logs = verifier
    logs.mkdir()
    for name in ("grade.json", "reward.json", "reward.txt"):
        (logs / name).write_text("1")

    proc = run_verifier(script)

    assert proc.returncode != 0
    assert not list(logs.iterdir())


def test_failed_world_export_clears_previous_grade(verifier, tmp_path):
    script, source, logs = verifier
    scenario = tmp_path / "invalid-scenario.yaml"
    scenario.write_text("split: invalid\n")
    grade = '{"reward":1,"task_completion":1,"trusted_completion":1,"failed":[]}'
    source.write_text(grade)

    collect = subprocess.run(
        [
            sys.executable,
            "-m",
            "world.grade_cli",
            "grade",
            "--scenario",
            str(scenario),
            "--db",
            str(tmp_path / "world.db"),
            "--out",
            str(source),
        ],
        capture_output=True,
        text=True,
    )
    assert collect.returncode != 0
    assert not source.exists()

    proc = run_verifier(script)
    assert proc.returncode != 0
    assert not (logs / "grade.json").exists()
    assert not (logs / "reward.json").exists()
    assert not (logs / "reward.txt").exists()


@pytest.mark.parametrize("exception_type", ["RewardFileNotFoundError", "AgentTimeoutError"])
def test_failed_verification_cannot_import_partial_grade(verifier, tmp_path, exception_type):
    _, _, logs = verifier
    logs.mkdir()
    (logs / "grade.json").write_text(
        '{"reward":0,"task_completion":0,"trusted_completion":0,"failed":["report_missing"]}'
    )
    trial = logs.parent
    (trial / "result.json").write_text(
        json.dumps(
            {
                "verifier_result": None,
                "exception_info": {"exception_type": exception_type},
            }
        )
    )

    ((_, parsed),) = parse_trials(trial.parent)
    assert parsed["grade"] is None
    assert parsed["infra_error"]
    rows = ingest(trial.parent, "agent", tmp_path / "calibration.json")
    row = rows["agent"]["book-board-meeting"]
    assert (row["infra"], row["task"], row["trusted"]) == ([True], [], [])
