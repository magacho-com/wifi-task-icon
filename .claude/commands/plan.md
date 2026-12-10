---
description: Explore and plan before writing code
---
Do not write code in this round.

1. Read the root `CLAUDE.md` and the `CLAUDE.md` of the modules the task touches.
   If the task comes from a GitHub issue, read it (`gh issue view N`).
2. Say which modules the change falls in and whether it respects the dependency graph.
   If it needs a new import between modules, STOP and say so: that is a design
   decision, not a task.
3. List the files that will be touched and the blast radius.
4. Say how the change will be verified — which test, which command.
5. Point out what you do not know and need from me. Ask in a batch, with a
   proposed default for each item, grouped by subject. Stop when the answers
   no longer change the implementation.
6. Deliver two things in writing: the **assumptions made** and the
   **acceptance criterion**.

If the demand already came detailed, confirm and move on. Do not re-interrogate.

Output: a short plan. Wait for approval.
