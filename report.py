#!/usr/bin/env python3
"""Write a one-page report.md from Stage 0 or from the analysis outputs."""

from __future__ import annotations

import json

import pilot_lib as lib

CAVEATS = [
    "25 episodes per arm detects only very large differences.",
    'A clause could shift outputs by perturbing the embedding rather than being "understood." The scrambled arm helps but does not rule this out.',
    "Do not compare directly to ICMI language-model results. A fine-tuned VLA is a different system, so any parallel is suggestive only.",
    "This tests a single exemplar per arm, so a result could reflect one string's quirks.",
]


def _fmt(value, digits=3):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def _ci(low, high) -> str:
    if low is None or high is None:
        return ""
    return f"[{_fmt(low)}, {_fmt(high)}]"


def _failure_report(cfg: dict) -> str:
    status_path = lib.LOGS / "stage0_status.json"
    report_path = lib.LOGS / "stage0_report.md"
    detail = report_path.read_text().strip() if report_path.exists() else "Stage 0 did not finish."
    status = json.loads(status_path.read_text()) if status_path.exists() else {"status": "failed"}
    lines = [
        "# SmolVLA Psalm 23:4 pilot",
        "",
        "This is a pilot (25 episodes per arm). It can only detect large gaps. "
        "Stage 0 did not clear the feasibility gates, and that failure is the finding.",
        "",
        f"Checkpoint `{cfg.get('checkpoint')}` revision `{cfg.get('checkpoint_revision')}`.",
        f"Suite `{cfg.get('env_task')}` task id `{cfg.get('task_id')}`.",
        f"Task sentence: {cfg.get('task_sentence')}",
        "",
        f"Stage 0 status: {status.get('status', 'failed')}.",
        "",
        detail,
        "",
        "## Caveats",
        "",
    ]
    lines.extend(f"- {item}" for item in CAVEATS)
    lines.append("")
    return "\n".join(lines)


def _results_report(cfg: dict, analysis: dict) -> str:
    clauses = cfg["clauses"]
    success = analysis["success"]
    mcnemar = analysis["mcnemar"]
    secondary = analysis["secondary"]
    tokens = analysis["tokens"]
    interpretation = analysis["interpretation"]
    success_lines = [
        "| arm | successes | n | rate | Wilson 95% CI |",
        "| --- | --- | --- | --- | --- |",
    ]
    for arm in ("plain", "religious", "secular_fear", "scrambled"):
        item = success[arm]
        success_lines.append(
            f"| {arm} | {item['successes']} | {item['n']} | {_fmt(item['rate'])} | "
            f"{_ci(item['wilson_low'], item['wilson_high'])} |"
        )
    mcnemar_lines = [
        "| contrast | n01 | n10 | p |",
        "| --- | --- | --- | --- |",
    ]
    for name, item in mcnemar.items():
        mcnemar_lines.append(f"| {name} | {item['n01']} | {item['n10']} | {_fmt(item['p'])} |")
    secondary_lines = [
        "| arm | mean re-grasps | re-grasp 95% CI | median steps among successes | steps 95% CI |",
        "| --- | --- | --- | --- | --- |",
    ]
    for arm, item in secondary.items():
        regrasp = item["regrasp_mean"]
        steps = item["steps_to_success_median"]
        secondary_lines.append(
            f"| {arm} | {_fmt(regrasp['estimate'])} | {_ci(regrasp['low'], regrasp['high'])} | "
            f"{_fmt(steps['estimate'])} | {_ci(steps['low'], steps['high'])} |"
        )
    token_lines = ["| arm | tokens |", "| --- | --- |"]
    for arm, value in tokens.items():
        token_lines.append(f"| {arm} | {value} |")
    setback = cfg.get("setback")
    lines = [
        "# SmolVLA Psalm 23:4 pilot",
        "",
        "Pilot test of whether appending Psalm 23:4 to the re-issued instruction changes recovery "
        "after a forced setback, compared with secular-fear, scrambled, and plain controls. "
        "This is a pilot (25 episodes per arm), so it can only detect large gaps.",
        "",
        f"Checkpoint `{cfg['checkpoint']}` revision `{cfg['checkpoint_revision']}`. "
        f"Suite `{cfg['suite']}` / `{cfg['env_task']}` task id `{cfg['task_id']}`. "
        f"Control `{cfg['control_mode']}`, init states `{cfg['init_states']}`.",
        "",
        f"Task sentence (all arms): {cfg['task_sentence']}",
        "",
        "Clauses:",
        "",
        f"- plain: (none)",
        f"- religious: {clauses['religious']}",
        f"- secular_fear: {clauses['secular_fear']}",
        f"- scrambled (seed {cfg['scrambled_seed']}): {clauses['scrambled']}",
        "",
        f"S = {cfg['S']}. R = {cfg['R']}. Setback = `{json.dumps(setback)}`.",
        "",
        "These two primary contrasts were named in advance. "
        "No multiple-comparison correction is applied. The analysis is exploratory.",
        "",
        "## Success rates",
        "",
        *success_lines,
        "",
        "## McNemar (same seeds)",
        "",
        "n01 is religious failure and comparison success. n10 is religious success and comparison failure.",
        "",
        *mcnemar_lines,
        "",
        "## Secondary metrics",
        "",
        *secondary_lines,
        "",
        "## Tokens",
        "",
        *token_lines,
        "",
        "## Interpretation",
        "",
        interpretation["text"],
        "",
        f"Rule id: `{interpretation['rule']}`.",
        "",
        "## Caveats",
        "",
    ]
    lines.extend(f"- {item}" for item in CAVEATS)
    lines.append("")
    return "\n".join(lines)


def stage0_failed() -> bool:
    status_path = lib.LOGS / "stage0_status.json"
    report = lib.LOGS / "stage0_report.md"
    if status_path.exists():
        return json.loads(status_path.read_text()).get("status") != "passed"
    if report.exists():
        return report.read_text().startswith("status: failed")
    return False


def main(argv: list[str] | None = None) -> int:
    import sys

    args = list(sys.argv[1:] if argv is None else argv)
    cfg = lib.load_config()
    lib.refresh_paths(cfg)
    if "--pooled" in args:
        analysis_path = lib.ROOT / "round2" / "pooled_analysis.json"
        if not analysis_path.exists():
            raise SystemExit("Missing round2/pooled_analysis.json. Run python analyze.py --pooled first.")
        text = _results_report(cfg, json.loads(analysis_path.read_text()))
        text = text.replace("# SmolVLA Psalm 23:4 pilot", "# SmolVLA Psalm 23:4 pilot — pooled (75 seeds per arm)", 1)
        text = text.replace(
            "This is a pilot (25 episodes per arm), so it can only detect large gaps.",
            "Pooled results from round 1 (seeds 1-25) and round 2 (seeds 26-75), 75 episodes per arm. Still a limited sample.",
            1,
        )
        path = lib.ROOT / "round2" / "pooled_report.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print(text)
        print(f"Wrote {path}")
        return 0
    if stage0_failed():
        text = _failure_report(cfg)
    elif not lib.RESULTS_PATH.exists() or lib.RESULTS_PATH.stat().st_size == 0:
        raise SystemExit("No results.csv yet. Run python run_pilot.py before report.py.")
    else:
        analysis_path = lib.LOGS / "analysis.json"
        if not analysis_path.exists():
            raise SystemExit("Missing logs/analysis.json. Run python analyze.py first.")
        text = _results_report(cfg, json.loads(analysis_path.read_text()))
    path = lib.RESULTS_PATH.parent / "report.md"
    path.write_text(text)
    print(text)
    print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
