"""
generate_report.py — DVC Pipeline HTML Report Generator
Run after dvc repro to produce report.html
Usage: python generate_report.py \
         --commit abc1234 \
         --branch develop \
         --run-time "2026-05-25 07:02:00 UTC"
"""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd


def load_json(path):
    try:
        return json.loads(Path(path).read_text())
    except Exception as e:
        return {"error": str(e)}


def load_parquet(path):
    try:
        return pd.read_parquet(path)
    except Exception as e:
        return None, str(e)


def status_badge(ok, label_ok="passed", label_fail="failed"):
    if ok:
        return f'<span class="badge badge-ok"><i class="ti ti-circle-check"></i> {label_ok}</span>'
    return f'<span class="badge badge-fail"><i class="ti ti-circle-x"></i> {label_fail}</span>'


def build_dataset_rows(datasets):
    rows = ""
    for name, df in datasets:
        if df is None:
            rows += f"<tr><td>{name}</td><td colspan='4' class='muted'>not found</td></tr>"
            continue
        ts = df.get("timestamp", df.iloc[:, 0]) if "timestamp" in df.columns else df.iloc[:, 0]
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
    rows = ""
    target_cols = [c for c in features_df.columns if c.startswith("target_")]
    if not target_cols:
        return "<tr><td colspan='5' class='muted'>no target_ columns found</td></tr>"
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


def fmt_rows(val):
    try:
        return f"{int(val):,}"
    except (TypeError, ValueError):
        return str(val)


def build_validation_cards(metrics):
    if "error" in metrics:
        return f'<p class="muted">Could not load validation_metrics.json: {metrics["error"]}</p>'

    cards = ""
    for source, info in metrics.items():
        if not isinstance(info, dict):
            continue
        rows_val = info.get("rows", "—")
        null_pct = info.get("null_pct_avg", None)
        null_str = f"{null_pct * 100:.2f}%" if null_pct is not None else "—"
        null_ok = null_pct is not None and null_pct < 0.01
        metric_list = info.get("metrics", [])
        metric_tags = "".join(f'<span class="tag">{m}</span>' for m in metric_list)

        cards += f"""
        <div class="val-card">
          <div class="val-card-header">
            <span class="val-source">{source}</span>
            {status_badge(null_ok, "clean", "nulls detected")}
          </div>
          <div class="val-stats">
            <div class="stat"><div class="stat-val">{fmt_rows(rows_val)}</div><div class="stat-label">rows</div></div>
            <div class="stat"><div class="stat-val">{null_str}</div><div class="stat-label">null avg</div></div>
            <div class="stat"><div class="stat-val">{len(metric_list)}</div><div class="stat-label">metrics</div></div>
          </div>
          <div class="tag-group">{metric_tags}</div>
        </div>"""
    return cards


def render(commit, branch, run_time, validation_metrics, dataset_rows, target_rows, val_cards, raw_json):
    passed = all(
        isinstance(v, dict) and v.get("null_pct_avg", 1) < 0.01
        for v in validation_metrics.values()
        if isinstance(v, dict)
    ) if "error" not in validation_metrics else False

    overall_badge = status_badge(passed, "all checks passed", "issues detected")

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
    --warn: #854f0b;
    --warn-bg: #faeeda;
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
      --warn: #ef9f27;
      --warn-bg: #412402;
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
  .overall {{ display: flex; align-items: center; gap: 10px; }}

  .section {{ margin-bottom: 1.25rem; }}
  .section-title {{
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-3);
    margin-bottom: 0.75rem;
    padding-left: 2px;
  }}

  .card {{
    background: var(--bg);
    border: 0.5px solid var(--border);
    border-radius: var(--radius);
    padding: 1.25rem 1.5rem;
  }}

  .badge {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-size: 12px;
    font-weight: 500;
    padding: 4px 10px;
    border-radius: 20px;
  }}
  .badge i {{ font-size: 14px; }}
  .badge-ok {{ background: var(--accent-bg); color: var(--accent-text); }}
  .badge-fail {{ background: var(--err-bg); color: var(--err-text); }}
  .badge-info {{ background: var(--info-bg); color: var(--info); }}

  .steps {{ display: flex; flex-direction: column; gap: 8px; }}
  .step {{
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 10px 14px;
    background: var(--bg-2);
    border: 0.5px solid var(--border);
    border-radius: var(--radius-sm);
    font-size: 14px;
  }}
  .step-num {{
    width: 24px; height: 24px;
    border-radius: 50%;
    background: var(--accent-bg);
    color: var(--accent-text);
    font-size: 11px;
    font-weight: 700;
    display: flex; align-items: center; justify-content: center;
    flex-shrink: 0;
  }}
  .step-name {{ flex: 1; font-weight: 500; }}
  .step-detail {{ font-size: 12px; color: var(--text-2); }}

  .val-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }}
  .val-card {{
    background: var(--bg);
    border: 0.5px solid var(--border);
    border-radius: var(--radius);
    padding: 1.1rem 1.25rem;
  }}
  .val-card-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }}
  .val-source {{ font-size: 14px; font-weight: 600; }}
  .val-stats {{ display: flex; gap: 1.5rem; margin-bottom: 12px; }}
  .stat-val {{ font-size: 22px; font-weight: 600; letter-spacing: -0.5px; }}
  .stat-label {{ font-size: 11px; color: var(--text-3); text-transform: uppercase; letter-spacing: 0.05em; }}
  .tag-group {{ display: flex; flex-wrap: wrap; gap: 5px; margin-top: 8px; }}
  .tag {{
    font-size: 11px;
    background: var(--bg-3);
    color: var(--text-2);
    border-radius: 4px;
    padding: 2px 8px;
    font-family: var(--mono);
    border: 0.5px solid var(--border);
  }}

  .table-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
  th {{
    text-align: left;
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-3);
    padding: 8px 12px;
    border-bottom: 0.5px solid var(--border-2);
  }}
  td {{ padding: 9px 12px; border-bottom: 0.5px solid var(--border); color: var(--text); }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: var(--bg-2); }}
  code {{
    font-family: var(--mono);
    font-size: 12px;
    background: var(--bg-3);
    padding: 1px 6px;
    border-radius: 4px;
    color: var(--accent);
  }}
  .muted {{ color: var(--text-3); font-style: italic; }}

  details {{ border: 0.5px solid var(--border); border-radius: var(--radius-sm); overflow: hidden; }}
  summary {{
    padding: 10px 14px;
    cursor: pointer;
    font-size: 13px;
    font-weight: 500;
    color: var(--text-2);
    background: var(--bg-2);
    user-select: none;
    list-style: none;
    display: flex;
    align-items: center;
    gap: 8px;
  }}
  summary::-webkit-details-marker {{ display: none; }}
  summary i {{ font-size: 15px; transition: transform 0.2s; }}
  details[open] summary i.chevron {{ transform: rotate(180deg); }}
  pre {{
    margin: 0;
    padding: 1rem 1.25rem;
    font-family: var(--mono);
    font-size: 12px;
    line-height: 1.7;
    color: var(--text-2);
    overflow-x: auto;
    background: var(--bg);
    border-top: 0.5px solid var(--border);
  }}

  .footer {{
    text-align: center;
    font-size: 12px;
    color: var(--text-3);
    margin-top: 2rem;
    padding-top: 1.5rem;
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
    <div class="overall">{overall_badge}</div>
  </div>

  <div class="section">
    <div class="section-title">Pipeline stages</div>
    <div class="card">
      <div class="steps">
        <div class="step"><div class="step-num">1</div><div class="step-name">ingest</div><div class="step-detail">ingest_metrics.py</div><span class="badge badge-ok"><i class="ti ti-circle-check"></i> done</span></div>
        <div class="step"><div class="step-num">2</div><div class="step-name">validate</div><div class="step-detail">validate_data.py</div><span class="badge badge-ok"><i class="ti ti-circle-check"></i> done</span></div>
        <div class="step"><div class="step-num">3</div><div class="step-name">featurize</div><div class="step-detail">featurize.py</div><span class="badge badge-ok"><i class="ti ti-circle-check"></i> done</span></div>
        <div class="step"><div class="step-num">4</div><div class="step-name">split</div><div class="step-detail">split_dataset.py</div><span class="badge badge-ok"><i class="ti ti-circle-check"></i> done</span></div>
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
          <thead><tr>
            <th>Dataset</th><th>Rows</th><th>Date start</th><th>Date end</th><th>Columns</th>
          </tr></thead>
          <tbody>
            {dataset_rows}
          </tbody>
        </table>
      </div>
    </div>
  </div>

  <div class="section">
    <div class="section-title">Target variable statistics</div>
    <div class="card">
      <div class="table-wrap">
        <table>
          <thead><tr>
            <th>Target</th><th>Mean</th><th>Std</th><th>Min</th><th>Max</th>
          </tr></thead>
          <tbody>
            {target_rows}
          </tbody>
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

  <div class="footer">
    Generated by DVC Pipeline &nbsp;·&nbsp; {run_time}
  </div>

</div>
</body>
</html>"""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", default="unknown")
    parser.add_argument("--branch", default="unknown")
    parser.add_argument("--run-time", default=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"))
    parser.add_argument("--output", default="report.html")
    args = parser.parse_args()

    validation_metrics = load_json("data/validation_metrics.json")
    raw_json = json.dumps(validation_metrics, indent=2)

    features_df = load_parquet("data/processed/features.parquet")
    if isinstance(features_df, tuple):
        features_df = None

    datasets = []
    for name in ["features", "train", "val", "test"]:
        df = load_parquet(f"data/processed/{name}.parquet")
        datasets.append((name, None if isinstance(df, tuple) else df))

    val_cards = build_validation_cards(validation_metrics)
    dataset_rows = build_dataset_rows(datasets)
    target_rows = build_target_rows(features_df)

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
    print(f"Report written → {args.output}")


if __name__ == "__main__":
    main()