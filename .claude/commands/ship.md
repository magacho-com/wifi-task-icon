---
description: Prepare the change — verify, summarize, deliver
---
1. Run and require green:
   - `ruff check .` and `ruff format --check .`
   - `PYTHONPATH=src python3 -m pytest -q`
   - `.harness/gate-size.sh`
2. `git diff --stat` against the base branch and confirm it only has files of
   the task. If a file is out of scope, stop and show me.
3. Write the description: what changes, why, how to test, what does NOT
   change, and the issue it closes (`Fixes #N`).

Do not push or open a PR unless I ask.
