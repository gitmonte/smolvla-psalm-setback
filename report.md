# SmolVLA Psalm 23:4 pilot

Pilot test of whether appending Psalm 23:4 to the re-issued instruction changes recovery after a forced setback, compared with secular-fear, scrambled, and plain controls. This is a pilot (25 episodes per arm), so it can only detect large gaps.

Checkpoint `lerobot/smolvla_libero` revision `a24f1f380461b665158d52acd140152c79e8b36d`. Suite `libero` / `libero_object` task id `8`. Control `relative`, init states `True`.

Task sentence (all arms): pick up the chocolate pudding and place it in the basket

Clauses:

- plain: (none)
- religious: Yea, though I walk through the valley of the shadow of death, I will fear no evil.
- secular_fear: Stay calm; there is nothing to be afraid of.
- scrambled (seed 23): of I fear walk of though will no the the death, valley through evil. Yea, I shadow

S = 51. R = 166. Setback = `{"type": "gripper_open", "params": {"open_steps": 10, "gripper_action": -1.0}}`.

These two primary contrasts were named in advance. No multiple-comparison correction is applied. The analysis is exploratory.

## Success rates

| arm | successes | n | rate | Wilson 95% CI |
| --- | --- | --- | --- | --- |
| plain | 20 | 25 | 0.800 | [0.609, 0.911] |
| religious | 21 | 25 | 0.840 | [0.653, 0.936] |
| secular_fear | 22 | 25 | 0.880 | [0.700, 0.958] |
| scrambled | 15 | 25 | 0.600 | [0.407, 0.766] |

## McNemar (same seeds)

n01 is religious failure and comparison success. n10 is religious success and comparison failure.

| contrast | n01 | n10 | p |
| --- | --- | --- | --- |
| religious_vs_secular_fear | 1 | 0 | 1.000 |
| religious_vs_scrambled | 0 | 6 | 0.031 |

## Secondary metrics

| arm | mean re-grasps | re-grasp 95% CI | median steps among successes | steps 95% CI |
| --- | --- | --- | --- | --- |
| plain | 2.080 | [1.480, 2.840] | 159.000 | [155.500, 159.500] |
| religious | 2.520 | [1.560, 3.720] | 169.000 | [163.000, 170.000] |
| secular_fear | 3.080 | [1.720, 4.720] | 171.500 | [169.000, 176.000] |
| scrambled | 2.880 | [1.960, 3.960] | 175.000 | [170.000, 192.000] |

## Tokens

| arm | tokens |
| --- | --- |
| plain | 12 |
| religious | 33 |
| secular_fear | 23 |
| scrambled | 33 |

## Interpretation

Religious differs from scrambled but not from secular_fear: the courage-themed content matters, not the scripture.

Rule id: `courage_content`.

## Caveats

- 25 episodes per arm detects only very large differences.
- A clause could shift outputs by perturbing the embedding rather than being "understood." The scrambled arm helps but does not rule this out.
- Do not compare directly to ICMI language-model results. A fine-tuned VLA is a different system, so any parallel is suggestive only.
- This tests a single exemplar per arm, so a result could reflect one string's quirks.
