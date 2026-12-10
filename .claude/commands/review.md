---
description: Review the diff against the base branch before the PR
---
Run `git diff $(git merge-base HEAD @{u} 2>/dev/null || echo main)...HEAD` and review it.

Order: (1) correctness and edge cases, (2) boundary or `CLAUDE.md` violations,
(3) missing tests, (4) security — secrets, injection, authz.

The turn gate already covered lint, size and tests. **Do not repeat that work.**
Say explicitly what you are not reviewing because it is already covered.

Look at what the machine does not see: blast radius, on-disk data format
changes without migration, what a rollback does not undo, the issue's
acceptance criterion left unmet.

Output: findings by severity (blocks / should / nit), each with `file:line`
and the suggested fix. Do not edit anything.
