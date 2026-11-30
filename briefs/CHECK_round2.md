# Grok Build check: SmolVLA round 2 seed count and output paths

Read the project at ~/projects/smolvla-psalm. Review ONLY this scoped change
against the backup of the pre-change files in old/round2-src-20261130-005246/
and old/config.json.round1-frozen.

Do not invent new arms, clauses, or analysis rules. Do not start a pod or
spend money.

## What was requested

- Change the seed count to 50 per arm (4 arms, 200 episodes).
- Prefer new seeds 25-74 and also support a pooled 75-per-arm result.
- Keep checkpoint revision a24f1f380461b665158d52acd140152c79e8b36d, S=51,
  R=166, gripper_open setback (open_steps=10), the same clauses, and
  scrambled seed 23.
- Write this run's results to a new round2/ folder so the existing
  results.csv and report.md at the project root (round 1) stay untouched.
- Stage 0 on the pod will use --confirm-env: run gates 1-2 only (environment
  + smoke) and must not change frozen S, R, or the setback.
- Spend guard: stop (not terminate) this round before $1.50 at $0.70/hr;
  tools/spend_guard_round2.sh sleeps 7200s ($1.40) then sources
  /etc/rp_environment and runs `runpodctl stop pod`, with shutdown -h fallback.
  It must not print that environment file.

## Seed choice to verify

Round 1 used seeds 1-25, so seeds 25-74 would overlap on seed 25. The code
must use seeds 26-75 (50 new seeds) and pool 1-25 with 26-75 for 75 unique
seeds per arm. Confirm config.json has exactly those 50 seeds and that no
other frozen fields changed (except the new output_dir).

## Checks (PASS only if all hold)

1. config.json still frozen, S=51, R=166, checkpoint_revision
   a24f1f380461b665158d52acd140152c79e8b36d, same clauses, scrambled_seed 23,
   gripper_open open_steps=10, gripper_action -1.0. The only intentional
   additions/changes are seeds (26-75) and output_dir="round2".
2. New pilot/analyze/report output goes under round2/ (results.csv, report.md,
   logs, videos). Writing to or truncating the project-root results.csv or
   report.md would be a FAIL.
3. `python analyze.py --pooled` and `python report.py --pooled` write
   round2/pooled_analysis.json and round2/pooled_report.md and refuse to pool
   if any (arm, seed) pair overlaps. They must not modify root results.csv or
   report.md.
4. `python stage0.py --confirm-env` on a frozen config runs gates 1-2 only and
   does not change S, R, or the setback. Plain `python stage0.py` on a frozen
   config still skips recalibration.
5. tools/spend_guard_round2.sh stops (does not terminate/remove) under the
   $1.50 cap as described, and does not echo API keys or /etc/rp_environment.
6. Syntax is valid Python.

Write a short verdict at the top: PASS or FAIL, with a bullet list of findings.
If FAIL, say exactly what must be fixed. Write the review to
reviews/code_review_round2.md.
