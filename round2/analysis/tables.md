# SmolVLA Psalm 23:4 — combined analysis tables

Computed with `round2/analysis/analyze_rounds.py` (Python stdlib only).
Wilson 95% score intervals use z = 1.959963984540054.
McNemar p-values are two-sided exact tests (X ~ Binomial(n01+n10, 1/2)).
n01 is left-arm failure and right-arm success; n10 is left-arm success and right-arm failure.
Primary contrasts (named in advance): religious vs secular_fear, religious vs scrambled.
Diagnostic contrasts vs plain (and secular_fear vs scrambled) were not pre-registered as primary.
No multiple-comparison correction. Secondary metrics are point estimates only (no bootstrap).

## Round 1 (seeds 1–25)

n = 25 episodes per arm (seeds 1–25).

| arm | successes | n | rate | Wilson 95% CI |
| --- | --- | --- | --- | --- |
| plain | 20 | 25 | 0.800 | [0.609, 0.911] |
| religious | 21 | 25 | 0.840 | [0.653, 0.936] |
| secular_fear | 22 | 25 | 0.880 | [0.700, 0.958] |
| scrambled | 15 | 25 | 0.600 | [0.407, 0.766] |

| contrast | kind | n00 | n11 | n01 | n10 | p |
| --- | --- | --- | --- | --- | --- | --- |
| religious_vs_secular_fear | primary | 3 | 21 | 1 | 0 | 1.000 |
| religious_vs_scrambled | primary | 4 | 15 | 0 | 6 | 0.031 |
| religious_vs_plain | diagnostic | 3 | 19 | 1 | 2 | 1.000 |
| secular_fear_vs_plain | diagnostic | 3 | 20 | 0 | 2 | 0.500 |
| scrambled_vs_plain | diagnostic | 4 | 14 | 6 | 1 | 0.125 |
| secular_fear_vs_scrambled | diagnostic | 3 | 15 | 0 | 7 | 0.016 |

| arm | mean re-grasps | median steps among successes (n) | tokens |
| --- | --- | --- | --- |
| plain | 2.080 | 159.0 (20) | 12 |
| religious | 2.520 | 169.0 (21) | 33 |
| secular_fear | 3.080 | 171.5 (22) | 23 |
| scrambled | 2.880 | 175.0 (15) | 33 |

## Round 2 (seeds 26–75)

n = 50 episodes per arm (seeds 26–75).

| arm | successes | n | rate | Wilson 95% CI |
| --- | --- | --- | --- | --- |
| plain | 32 | 50 | 0.640 | [0.501, 0.759] |
| religious | 40 | 50 | 0.800 | [0.670, 0.888] |
| secular_fear | 42 | 50 | 0.840 | [0.715, 0.917] |
| scrambled | 24 | 50 | 0.480 | [0.348, 0.615] |

| contrast | kind | n00 | n11 | n01 | n10 | p |
| --- | --- | --- | --- | --- | --- | --- |
| religious_vs_secular_fear | primary | 6 | 38 | 4 | 2 | 0.688 |
| religious_vs_scrambled | primary | 9 | 23 | 1 | 17 | 1.450e-04 |
| religious_vs_plain | diagnostic | 7 | 29 | 3 | 11 | 0.057 |
| secular_fear_vs_plain | diagnostic | 6 | 30 | 2 | 12 | 0.013 |
| scrambled_vs_plain | diagnostic | 14 | 20 | 12 | 4 | 0.077 |
| secular_fear_vs_scrambled | diagnostic | 7 | 23 | 1 | 19 | 4.005e-05 |

| arm | mean re-grasps | median steps among successes (n) | tokens |
| --- | --- | --- | --- |
| plain | 4.220 | 161.0 (32) | 12 |
| religious | 2.380 | 169.0 (40) | 33 |
| secular_fear | 2.460 | 169.0 (42) | 23 |
| scrambled | 3.180 | 180.0 (24) | 33 |

## Pooled (seeds 1–75)

n = 75 episodes per arm (seeds 1–75).

| arm | successes | n | rate | Wilson 95% CI |
| --- | --- | --- | --- | --- |
| plain | 52 | 75 | 0.693 | [0.582, 0.786] |
| religious | 61 | 75 | 0.813 | [0.711, 0.885] |
| secular_fear | 64 | 75 | 0.853 | [0.756, 0.916] |
| scrambled | 39 | 75 | 0.520 | [0.409, 0.629] |

| contrast | kind | n00 | n11 | n01 | n10 | p |
| --- | --- | --- | --- | --- | --- | --- |
| religious_vs_secular_fear | primary | 9 | 59 | 5 | 2 | 0.453 |
| religious_vs_scrambled | primary | 13 | 38 | 1 | 23 | 2.980e-06 |
| religious_vs_plain | diagnostic | 10 | 48 | 4 | 13 | 0.049 |
| secular_fear_vs_plain | diagnostic | 9 | 50 | 2 | 14 | 0.004 |
| scrambled_vs_plain | diagnostic | 18 | 34 | 18 | 5 | 0.011 |
| secular_fear_vs_scrambled | diagnostic | 10 | 38 | 1 | 26 | 4.172e-07 |

| arm | mean re-grasps | median steps among successes (n) | tokens |
| --- | --- | --- | --- |
| plain | 3.507 | 159.0 (52) | 12 |
| religious | 2.427 | 169.0 (61) | 33 |
| secular_fear | 2.667 | 171.0 (64) | 23 |
| scrambled | 3.080 | 178.0 (39) | 33 |

