import marimo

__generated_with = "0.19.8"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo

    return (mo,)


@app.cell
def _(mo):
    mo.md(
        """
        # SmolVLA Psalm 23:4 pilot

        Stage 0, Stage 1, and the report call the same functions as
        `stage0.py`, `run_pilot.py`, `analyze.py`, and `report.py`.
        Install dependencies with `bash setup_pod.sh`, then `source env.sh`,
        and open this file from the project directory. This notebook does not
        use the VPS.
        """
    )
    return


@app.cell
def _(mo):
    stage0_button = mo.ui.run_button(label="Run Stage 0")
    stage1_button = mo.ui.run_button(label="Run Stage 1")
    report_button = mo.ui.run_button(label="Analyze and write report")
    mo.vstack([stage0_button, stage1_button, report_button])
    return report_button, stage0_button, stage1_button


@app.cell
def _(stage0_button):
    stage0_status = None
    if stage0_button.value:
        import stage0

        stage0_status = stage0.main()
    stage0_status
    return


@app.cell
def _(stage1_button):
    stage1_status = None
    if stage1_button.value:
        import run_pilot

        stage1_status = run_pilot.main()
    stage1_status
    return


@app.cell
def _(report_button):
    report_status = None
    if report_button.value:
        import analyze
        import report

        analyze.main()
        report_status = report.main()
    report_status
    return


if __name__ == "__main__":
    app.run()
