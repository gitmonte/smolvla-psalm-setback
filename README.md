# SmolVLA Psalm 23:4 setback pilot

A small robot-control experiment: the same [SmolVLA](https://huggingface.co/lerobot/smolvla_libero) policy is given a pick-and-place task in LIBERO, with four prompt versions — a plain instruction, a Psalm 23:4 clause, a secular “do not fear” clause, and a scrambled control. After a short setback (the gripper is forced open), the run scores whether the policy still finishes the task.

The experiment idea comes from Hwang (2026), ICMI Working Paper No. 22, [As I Walk Through the Valley: Emotion as a Psalm Effect Driver](https://icmi-proceedings.com/ICMI-022-through-the-valley.html).

This repository is a flattened snapshot (one commit, no prior history). It includes the pilot code, both rounds of results, the combined analysis and independent recheck, the paper, and sample videos from round 1. It does not include GPU pod copies, local run logs, or virtual environments.

## Paper

Start here:

- [round2/paper.md](round2/paper.md) — combined report of round 1, round 2, and the pooled 75-seed analysis
- [round2/paper.html](round2/paper.html) — the same paper in a ready-to-present HTML page

Pooled result (75 unique seeds per arm): the religious arm recovered on 61/75 episodes (0.813, Wilson 95% CI [0.711, 0.885]) and the secular courage arm on 64/75 (0.853, [0.756, 0.916]). Those two arms were statistically indistinguishable (McNemar exact *p* = 0.453). Both beat the scrambled control (religious vs scrambled: 23 vs 1 discordant pairs, *p* = 2.98 × 10⁻⁶). Religious and secular courage prompts were indistinguishable at this sample size; this is not a claim that scripture does not matter.

## What’s in the snapshot

- `results.csv` — round 1 (seeds 1–25, 25 episodes per arm)
- `round2/results.csv` — round 2 (seeds 26–75, 50 episodes per arm)
- `round2/analysis/` — standard-library analysis, tables, and an independent recheck (verdict: PASS)
- `report.md` — the original machine-written round-1 report. The official interpretation is in the paper above.
- `config.json` — frozen run config (checkpoint, clauses, *S* = 51, *R* = 166, seeds 26–75)
- `videos/` — short example rollouts from round 1
- `check-r1/` — independent check of the round-1 numbers
- Python entry points: `stage0.py`, `run_pilot.py`, `pilot_lib.py`, `analyze.py`, `report.py`

## How to run

This is a GPU experiment. It expects LeRobot, LIBERO, MuJoCo, and a CUDA environment similar to the versions pinned in `config.json`. On a machine with those packages:

```bash
source env.sh
python stage0.py
python run_pilot.py
python analyze.py
python report.py
```

`analyze.py` and `report.py` expect a scientific Python stack (pandas, scipy, statsmodels). The combined-round numbers in this snapshot were also recomputed with standard-library scripts in `round2/analysis/`, which do not need those packages.

`colab/pilot.ipynb` is a notebook sketch of the same pilot.
