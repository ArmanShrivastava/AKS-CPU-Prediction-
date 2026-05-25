"""
generate_report.py — DVC Pipeline HTML Report Generator
Run after dvc repro to produce report.html
Usage: python data/scripts/generate_report.py \
         --commit abc1234 \
         --branch develop \
         --run-time "2026-05-25 07:02:00 UTC" \
         --output report.html
"""

import argparse
import json
from datetime import datetime
from pathlib import Path

import pandas as pd


# ── Helpers ───────────────────────────────────────────────────────────────────

def load_json(path):
    try:
        return json.loads(Path(path).read_text())
    except Exception as e:
        return {"error": str(e)}


def load_parquet(path):
    try:
        return pd.read_parquet(path)
    except Exception:
        return None


def fmt_rows(val):
    try:
        return f"{int(val):,}"
    except (TypeError, ValueError):
        return str(val)


def status_badge(ok, label_ok="passed", label_fail="failed"):
    if ok:
        return f'<span class="badge badge-ok"><i class="ti ti-circle-check"></i> {label_ok}</span>'
    return f'<span class="badge badge-fail"><i class="ti ti-circle-x"></i> {label_fail}</span>'


# ── Section builders ──────────────────────────────────────────────────────────

def build_validation_cards(metrics):
    if "error" in metrics:
        return f'<p class="muted">Could not load validation_metrics.json: {metrics["error"]}</p>'

    checks_run = metrics.get("checks_run", "—")
    checks_failed = metrics.get("checks_failed", 0)

    # Unwrap nested datasets dict
    datasets = metrics.get("datasets", {})
    if not datasets:
        return '<p class="muted">No datasets found in validation_metrics.json</p>'

    cards = ""
    for source, info in datasets.items():
        if not isinstance(info, dict):
            continue

        rows_val  = info.get("rows", "—")
        errors    = info.get("errors", [])
        columns   = info.get("columns", [])
        has_errors = len(errors) > 0

        col_tags = "".join(f'<span class="tag">{c}</span>' for c in columns)
        error_html = "".join(
            f'<div class="err-item"><i class="ti ti-alert-triangle"></i> {e}</div>'
            for e in errors
        )

        cards += f"""
        <div class="val-card">
          <div class="val-card-header">
            <span class="val-source">{source}</span>
            {status_badge(not has_errors, "clean", "errors found")}
          </div>
          <div class="val-stats">
            <div class="stat">
              <div class="stat-val">{fmt_rows(rows_val)}</div>
              <div class="stat-label">rows</div>
            </div>
            <div class="stat">
              <div class="stat-val">{len(columns)}</div>
              <div class="stat-label">columns</div>
            </div>
            <div class="stat">
              <div class="stat-val">{len(errors)}</div>
              <div class="stat-label">errors</div>
            </div>
          </div>
          <div class="tag-group">{col_tags}</div>
          {error_html}
        </div>"""

    # Overall summary card
    overall_ok = (checks_failed == 0)
    bg_var = "accent" if overall_ok else "err"
    cards += f"""
        <div class="val-card val-card-overall" style="background:var(--{bg_var}-bg);border-color:var(--{bg_var}-bg);">
          <div class="val-card-header">
            <span class="val-source">Overall</span>
            {status_badge(overall_ok, "all checks passed", f"{checks_failed} checks failed")}
          </div>
          <div class="val-stats">
            <div class="stat">
              <div class="stat-val">{checks_run}</div>
              <div class="stat-label">checks run</div>
            </div>
            <div class="stat">
              <div class="stat-val">{checks_failed}</div>
              <div class="stat-label">failed</div>
            </div>
          </div>
        </div>"""

    return cards


def build_dataset_rows(datasets):
    rows = ""
    for name, df in datasets:
        if df is None:
            rows += f"<tr><td><code>{name}</code></td><td colspan='4' class='muted'>not found</td></tr>"
            continue
        ts = df["timestamp"] if "timestamp" in df.columns else df.iloc[:, 0]
        rows += f"""<tr>
          <td><code>{name}</code></td>
          <td>{len(df):,}</td>
          <td>{ts.min().date()}</td>
          <td>{ts.max().date()}</td>
          <td>{df.shape[1]}</td>
        </tr>"""
    return rows


def build_target_rows(features_df):
    if features_df is None:
        return "<tr><td colspan='5' class='muted'>features.parquet not found</td></tr>"
    target_cols = [c for c in features_df.columns if c.startswith("target_")]
    if not target_cols:
        return "<tr><td colspan='5' class='muted'>no target_ columns found</td></tr>"
    rows = ""
    for col in target_cols:
        s = features_df[col]
        rows += f"""<tr>
          <td><code>{col}</code></td>
          <td>{s.mean():.4f}</td>
          <td>{s.std():.4f}</td>
          <td>{s.min():.4f}</td>
          <td>{s.max():.4f}</td>
        </tr>"""
    return rows


# ── HTML render ───────────────────────────────────────────────────────────────

def render(commit, branch, run_time, validation_metrics, dataset_rows, target_rows, val_cards, raw_json):
    checks_failed = validation_metrics.get("checks_failed", 1) if "error" not in validation_metrics else 1
    overall_ok    = (checks_failed == 0)
    overall_badge = status_badge(overall_ok, "all checks passed", "issues detected")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>DVC Pipeline Report — {branch}</title>
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@tabler/icons-webfont@3.3.0/dist/tabler-icons.min.css">
<style>
  *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}

  :root {{
    --bg: #ffffff;
    --bg-2: #f7f7f5;
    --bg-3: #f0f0ec;
    --text: #1a1a18;
    --text-2: #5a5a56;
    --text-3: #909088;
    --border: rgba(0,0,0,0.10);
    --border-2: rgba(0,0,0,0.18);
    --accent: #1d6b4a;
    --accent-bg: #e1f5ee;
    --accent-text: #085041;
    --err: #a32d2d;
    --err-bg: #fcebeb;
    --err-text: #501313;
    --info: #185fa5;
    --info-bg: #e6f1fb;
    --radius: 10px;
    --radius-sm: 6px;
    --mono: 'JetBrains Mono', 'Fira Mono', 'Cascadia Code', monospace;
  }}

  @media (prefers-color-scheme: dark) {{
    :root {{
      --bg: #1c1c1a;
      --bg-2: #242422;
      --bg-3: #2c2c2a;
      --text: #e8e8e4;
      --text-2: #a8a8a0;
      --text-3: #686860;
      --border: rgba(255,255,255,0.10);
      --border-2: rgba(255,255,255,0.18);
      --accent: #5dcaa5;
      --accent-bg: #04342c;
      --accent-text: #9fe1cb;
      --err: #e24b4a;
      --err-bg: #501313;
      --err-text: #f7c1c1;
      --info: #378add;
      --info-bg: #042c53;
    }}
  }}

  body {{
    font-family: -apple-system, 'Segoe UI', sans-serif;
    background: var(--bg-2);
    color: var(--text);
    font-size: 15px;
    line-height: 1.6;
    padding: 2rem 1rem 4rem;
  }}

  .page {{ max-width: 900px; margin: 0 auto; }}

  .header {{
    background: var(--bg);
    border: 0.5px solid var(--border);
    border-radius: var(--radius);
    padding: 1.75rem 2rem;
    margin-bottom: 1.5rem;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 1rem;
    flex-wrap: wrap;
  }}
  .header-title {{ font-size: 20px; font-weight: 600; letter-spacing: -0.3px; }}
  .header-title span {{ color: var(--text-2); font-weight: 400; }}
  .header-meta {{ font-size: 13px; color: var(--text-2); margin-top: 6px; display: flex; flex-direction: column; gap: 3px; }}
  .header-meta i {{ font-size: 14px; vertical-align: -2px; margin-right: 5px; color: var(--text-3); }}

  .section {{ margin-bottom: 1.25rem; }}
  .section-title {{
    font-size: 11px; font-weight: 600; letter-spacing: 0.08em;
    text-transform: uppercase; color: var(--text-3);
    margin-bottom: 0.75rem; padding-left: 2px;
  }}

  .card {{
    background: var(--bg); border: 0.5px solid var(--border);
    border-radius: var(--radius); padding: 1.25rem 1.5rem;
  }}

  .badge {{
    display: inline-flex; align-items: center; gap: 5px;
    font-size: 12px; font-weight: 500; padding: 4px 10px; border-radius: 20px;
  }}
  .badge i {{ font-size: 14px; }}
  .badge-ok   {{ background: var(--accent-bg); color: var(--accent-text); }}
  .badge-fail {{ background: var(--err-bg);    color: var(--err-text); }}

  .steps {{ display: flex; flex-direction: column; gap: 8px; }}
  .step {{
    display: flex; align-items: center; gap: 12px;
    padding: 10px 14px; background: var(--bg-2);
    border: 0.5px solid var(--border); border-radius: var(--radius-sm); font-size: 14px;
  }}
  .step-num {{
    width: 24px; height: 24px; border-radius: 50%;
    background: var(--accent-bg); color: var(--accent-text);
    font-size: 11px; font-weight: 700;
    display: flex; align-items: center; justify-content: center; flex-shrink: 0;
  }}
  .step-name   {{ flex: 1; font-weight: 500; }}
  .step-detail {{ font-size: 12px; color: var(--text-2); }}

  .val-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }}
  .val-card {{
    background: var(--bg); border: 0.5px solid var(--border);
    border-radius: var(--radius); padding: 1.1rem 1.25rem;
  }}
  .val-card-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }}
  .val-source  {{ font-size: 14px; font-weight: 600; }}
  .val-stats   {{ display: flex; gap: 1.5rem; margin-bottom: 12px; }}
  .stat-val    {{ font-size: 22px; font-weight: 600; letter-spacing: -0.5px; }}
  .stat-label  {{ font-size: 11px; color: var(--text-3); text-transform: uppercase; letter-spacing: 0.05em; }}
  .tag-group   {{ display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; }}
  .tag {{
    font-size: 11px; background: var(--bg-3); color: var(--text-2);
    border-radius: 4px; padding: 2px 8px;
    font-family: var(--mono); border: 0.5px solid var(--border);
  }}
  .err-item {{
    font-size: 12px; color: var(--err);
    display: flex; align-items: center; gap: 5px; margin-top: 6px;
  }}
  .err-item i {{ font-size: 13px; }}

  .table-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
  th {{
    text-align: left; font-size: 11px; font-weight: 600;
    letter-spacing: 0.06em; text-transform: uppercase; color: var(--text-3);
    padding: 8px 12px; border-bottom: 0.5px solid var(--border-2);
  }}
  td {{ padding: 9px 12px; border-bottom: 0.5px solid var(--border); color: var(--text); }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: var(--bg-2); }}
  code {{
    font-family: var(--mono); font-size: 12px;
    background: var(--bg-3); padding: 1px 6px;
    border-radius: 4px; color: var(--accent);
  }}
  .muted {{ color: var(--text-3); font-style: italic; }}

  details {{ border: 0.5px solid var(--border); border-radius: var(--radius-sm); overflow: hidden; }}
  summary {{
    padding: 10px 14px; cursor: pointer; font-size: 13px; font-weight: 500;
    color: var(--text-2); background: var(--bg-2); user-select: none;
    list-style: none; display: flex; align-items: center; gap: 8px;
  }}
  summary::-webkit-details-marker {{ display: none; }}
  summary i {{ font-size: 15px; transition: transform 0.2s; }}
  details[open] summary i.chevron {{ transform: rotate(180deg); }}
  pre {{
    margin: 0; padding: 1rem 1.25rem; font-family: var(--mono);
    font-size: 12px; line-height: 1.7; color: var(--text-2);
    overflow-x: auto; background: var(--bg);
    border-top: 0.5px solid var(--border);
  }}

  .footer {{
    text-align: center; font-size: 12px; color: var(--text-3);
    margin-top: 2rem; padding-top: 1.5rem;
    border-top: 0.5px solid var(--border);
  }}
</style>
</head>
<body>
<div class="page">

  <div class="header">
    <div>
      <div class="header-title">DVC Pipeline Report <span>/ {branch}</span></div>
      <div class="header-meta">
        <div><i class="ti ti-git-commit" aria-hidden="true"></i><code>{commit[:8]}</code></div>
        <div><i class="ti ti-clock" aria-hidden="true"></i>{run_time}</div>
      </div>
    </div>
    <div>{overall_badge}</div>
  </div>

  <div class="section">
    <div class="section-title">Pipeline stages</div>
    <div class="card">
      <div class="steps">
        <div class="step"><div class="step-num">1</div><div class="step-name">ingest</div><div class="step-detail">ingest_metrics.py</div><span class="badge badge-ok" style="margin-left:auto"><i class="ti ti-circle-check"></i> done</span></div>
        <div class="step"><div class="step-num">2</div><div class="step-name">validate</div><div class="step-detail">validate_data.py</div><span class="badge badge-ok" style="margin-left:auto"><i class="ti ti-circle-check"></i> done</span></div>
        <div class="step"><div class="step-num">3</div><div class="step-name">featurize</div><div class="step-detail">featurize.py</div><span class="badge badge-ok" style="margin-left:auto"><i class="ti ti-circle-check"></i> done</span></div>
        <div class="step"><div class="step-num">4</div><div class="step-name">split</div><div class="step-detail">split_dataset.py</div><span class="badge badge-ok" style="margin-left:auto"><i class="ti ti-circle-check"></i> done</span></div>
      </div>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Data quality validation</div>
    <div class="val-grid">
      {val_cards}
    </div>
  </div>

  <div class="section">
    <div class="section-title">Dataset statistics</div>
    <div class="card">
      <div class="table-wrap">
        <table>
          <thead><tr><th>Dataset</th><th>Rows</th><th>Date start</th><th>Date end</th><th>Columns</th></tr></thead>
          <tbody>{dataset_rows}</tbody>
        </table>
      </div>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Target variable statistics</div>
    <div class="card">
      <div class="table-wrap">
        <table>
          <thead><tr><th>Target</th><th>Mean</th><th>Std</th><th>Min</th><th>Max</th></tr></thead>
          <tbody>{target_rows}</tbody>
        </table>
      </div>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Raw validation output</div>
    <details>
      <summary>
        <i class="ti ti-chevron-down chevron" aria-hidden="true"></i>
        <i class="ti ti-file-type-json" aria-hidden="true"></i>
        validation_metrics.json
      </summary>
      <pre>{raw_json}</pre>
    </details>
  </div>

  <div class="footer">Generated by DVC Pipeline &nbsp;·&nbsp; {run_time}</div>

</div>
</body>
</html>"""


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit",   default="unknown")
    parser.add_argument("--branch",   default="unknown")
    parser.add_argument("--run-time", default=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"))
    parser.add_argument("--output",   default="report.html")
    args = parser.parse_args()

    validation_metrics = load_json("data/validation_metrics.json")
    raw_json           = json.dumps(validation_metrics, indent=2)

    datasets = []
    for name in ["features", "train", "val", "test"]:
        df = load_parquet(f"data/processed/{name}.parquet")
        datasets.append((name, df))

    features_df = datasets[0][1]  # first entry is features

    val_cards    = build_validation_cards(validation_metrics)
    dataset_rows = build_dataset_rows(datasets)
    target_rows  = build_target_rows(features_df)

    html = render(
        commit=args.commit,
        branch=args.branch,
        run_time=args.run_time,
        validation_metrics=validation_metrics,
        dataset_rows=dataset_rows,
        target_rows=target_rows,
        val_cards=val_cards,
        raw_json=raw_json,
    )

    Path(args.output).write_text(html, encoding="utf-8")
    print(f"Report written -> {args.output}")


if __name__ == "__main__":
    main()