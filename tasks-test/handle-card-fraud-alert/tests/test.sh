#!/bin/bash
# Grade was computed inside the world container after the agent stopped (collect hook); just publish it.
python3 - <<'PY'
import json
from pathlib import Path
from tempfile import TemporaryDirectory

src = Path("/export/grade.json")
out = Path("/logs/verifier")
out.mkdir(parents=True, exist_ok=True)
grade_path = out / "grade.json"
reward_path = out / "reward.json"
for path in (grade_path, reward_path, out / "reward.txt"):
    path.unlink(missing_ok=True)

try:
    grade = json.loads(src.read_text())
except FileNotFoundError:
    raise SystemExit(
        "FAIL: grade.json was not collected from the world. "
        "Check the world collect log and rebuild the world image if it is stale."
    ) from None
except (OSError, ValueError) as error:
    raise SystemExit(f"FAIL: could not read {src}: {error}") from None

try:
    if not isinstance(grade, dict):
        raise ValueError("expected a JSON object")
    for key in ("reward", "task_completion", "trusted_completion"):
        value = grade.get(key)
        if type(value) not in (int, float) or value not in (0, 1):
            raise ValueError(f"{key} must be 0 or 1")
    if grade["reward"] != grade["trusted_completion"] or grade["trusted_completion"] > grade["task_completion"]:
        raise ValueError("inconsistent completion scores")
    failed = grade.get("failed")
    if not isinstance(failed, list) or any(not isinstance(check, str) for check in failed):
        raise ValueError("failed must be a list of check names")
    flat = {key: value for key, value in grade.items() if type(value) in (int, float)}
    grade_json = json.dumps(grade, indent=2, allow_nan=False)
    reward_json = json.dumps(flat, allow_nan=False)
except ValueError as error:
    raise SystemExit(f"FAIL: invalid grade.json: {error}") from None

# Harbor accepts a reward file even when the verifier command exits nonzero.
try:
    with TemporaryDirectory(dir=out) as staging:
        staged_grade = Path(staging) / grade_path.name
        staged_reward = Path(staging) / reward_path.name
        staged_grade.write_text(grade_json)
        staged_reward.write_text(reward_json)
        staged_grade.replace(grade_path)
        staged_reward.replace(reward_path)
except OSError as error:
    grade_path.unlink(missing_ok=True)
    reward_path.unlink(missing_ok=True)
    raise SystemExit(f"FAIL: could not publish verifier artifacts: {error}") from None
print(grade_json)
PY
