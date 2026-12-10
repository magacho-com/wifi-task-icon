---
description: Read the harness trail and say what it reveals
---
Run `./.harness/stats.sh` (accepts `--since 7d|30d|all|YYYY-MM-DD`).

The script already prints the numbers. **Do not repeat them.** Your job is the
reading it does not do — and it is about what is missing, not what showed up:

1. **A gate that never fired.** A gate with zero failures on a long trail is
   either protecting something nobody tries to break, or switched off by
   mistake. Say which, looking at `coverage` and the ratchet state.
2. **A stalled ratchet.** A baseline that has not shrunk in a long time is
   frozen debt: the gate stopped the decay and nobody came back to pay it.
   Say how many entries there are and suggest where to start.
3. **Coverage gap.** `lint (absent)` or `formatter (off)` is not a footnote —
   it is verification this repository does not have. Say what it would cost
   to turn it on, and whether it would pass today.
4. **Anti-loop releasing often.** It is the sign that some gate fails
   legitimate work, which is failure mode #1: the team turns it off in two weeks.
5. **Permission mode.** If `bypassPermissions` predominates, the
   `permissions.allow` in `settings.json` is decoration and the production
   guard depends only on the hook.

Tell **"never fired"** apart from **"no data"**: zero on a two-day trail
asserts nothing. If the report is labelled as rebuilt from transcripts, treat
the numbers as an approximation of history, not as a measurement.

Output: at most five lines, each with a finding and what to do about it. If
there is no finding, say so in one line. Do not edit anything.
