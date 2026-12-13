# QA dashboard

Hachi publishes the latest full pytest report to GitHub Pages after a successful push to `main`.
The report includes the run summary, test outcomes, category totals, and failure details.

Open [the QA dashboard](https://opengigantic.github.io/hachi/) to view the latest published run.
Each successful deployment replaces the previous report.

## Enable the site

Open the repository settings and select **Pages**.
Set the build and deployment source to **GitHub Actions**.
The CI workflow then publishes the report after its required jobs pass on `main`.

## Build the dashboard locally

Run pytest with QA metrics enabled to generate a full report.

```bash
uv run pytest -q --qa-metrics
uv run python scripts/build_qa_dashboard.py --report-dir reports --output-dir site
```

Open `site/index.html` in a browser.
