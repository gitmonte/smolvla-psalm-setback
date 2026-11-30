# CHECK BRIEF r2 — re-check after FIX r1

You are the checker (Grok Build). Re-review the code in ~/projects/smolvla-psalm/ against PLAN.md and against reviews/code_review_r1.md. The builder (Cursor agent, composer-2.5) applied briefs/FIX_r1.md. Do not install packages, do not create a venv, do not use sudo, apt, pip, or conda, do not push or publish, and do not run GPU work. You may read files, run `python3 -m py_compile` on the `.py` files, and write the review.

Write your review to `reviews/code_review_r2.md`.

## Verdict

Start the review file with a single line: `VERDICT: PASS` or `VERDICT: FAIL`.
FAIL only if a must-fix item is still missing or wrong.

## Must-fix

Re-check all 11 must-fix items from briefs/CHECK.md. Pay special attention to item 2, which failed in r1:

Later arms must branch from the env at step S, including the episode clock. `restore_state` / `restore_branch_point` must rewind `LocalVectorEnv._elapsed_steps` to the prefix length, clear done/truncated/terminated/success on `vec._last`, and restore the inner env `timestep`. If the Stage 0 snapshot probe fails, Stage 1 must use `replay_prefix` for every arm, not only when `capture_state` raises. The one-arm `episode_length` cap of `S + R + open_steps + 1` is correct only if the clock is rewound on every arm.

Confirm the r1 nits that were requested in FIX_r1 (actual setback steps taken, `git commit -- config.json`, no duplicate `arm_order.jsonl` line on resume) if you have time; they are nits, not must-fix.

For each must-fix item, write PASS or FAIL with a file:function (or line) citation. If FAIL, list concrete remaining fixes in priority order.
