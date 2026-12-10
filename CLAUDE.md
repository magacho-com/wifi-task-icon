<!-- harness-generated: 0.3.0 sha=84b53e0a43c75f2d -->
# wifi-task-icon

python. Installed by harness:install 0.3.0 — autonomy ceiling:
`autonomo`, owner: Flavio Magacho (`.harness/harness.json`).

## Commands
- `PYTHONPATH=src python3 -m pytest -q` — tests (`network` and `history`, no GTK)
- `ruff check .` and `ruff format .` — lint (includes function-size limit) and format
- `./install.sh` — installs for the user and restarts the icon. GTK dependencies
  come from `apt` (see README), not from PyPI
- `./.harness/gate-size.sh` — size: a file above 400 lines does not grow
- `./.harness/gate-size.sh --tighten` — lowers the baseline of files that shrank
- `./.harness/stats.sh` — what the harness blocked, failed and froze

## Modules

- `src/wifi_task_icon`

Each has its own `CLAUDE.md`. Read the module's before editing inside it.

## Work tracking
- Demands live in GitHub issues (`gh issue list -R magacho-com/wifi-task-icon`).
  Start from an issue; if there is none, offer to open one before coding
- Commits reference the issue (`#N`); the one that finishes it uses `Fixes #N`
- Project language is English: code, UI, docs, commits and issues

## Never
- Commit `.env*` or any credential
- Grow a file that is already above the size ceiling. If the change fits
  there, it fits in a new file with its own responsibility
- Split a file into `-part2` to pass the gate: it satisfies the number and
  makes the code worse. Split by responsibility or do not split
- Change the on-disk format (CSV columns, `names.json`, config keys) without
  a migration that keeps the user's existing data — see `migrate_legacy_files`

## Before starting
When the task touches what `install.sh` writes outside the repository
(`~/.local`, autostart) or the user's `names.json`/history, ask before
writing. Ask in a batch, with a proposed default for each question. Deliver
the assumptions and the acceptance criterion in writing. A small, reversible
task deserves no question at all.

## When finishing a task
A hook runs the gates (size, lint and, if `.py` was touched, the whole test
suite) on the files of this session. If it reports an error, fix it before
saying you are done — it is not optional, and it is not about someone else's work.
