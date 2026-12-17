#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Single-Page Legal & Technical Compliance Verification Report Generator.
Produces a neutral, audit-grade HTML verification report mapped to statutory clauses
(EU GDPR/AI Act, China PIPL/Data Assetization, US BIPA/CPRA) for CTO / Legal / Auditor review.
"""
from __future__ import annotations

import datetime
import html
import json
from pathlib import Path
from typing import Any


def _status_badge(status: str) -> tuple[str, str, str]:
    s = status.upper()
    if s == "RED":
        return "🔴 高危红灯 / CRITICAL FAIL", "#ef4444", "rgba(239, 68, 68, 0.14)"
    if s == "YELLOW":
        return "🟡 风险黄灯 / WARNING", "#f59e0b", "rgba(245, 158, 11, 0.14)"
    return "🟢 合规绿灯 / PASS", "#10b981", "rgba(16, 185, 129, 0.14)"


def _aggregate_status(results: list[dict[str, Any]]) -> str:
    statuses = {r.get("status", "RED").upper() for r in results}
    if "RED" in statuses:
        return "RED"
    if "YELLOW" in statuses:
        return "YELLOW"
    return "GREEN"


def _format_metrics_rows(metrics: dict[str, Any]) -> str:
    rows = []
    for k, v in metrics.items():
        val_str = json.dumps(v, ensure_ascii=False) if isinstance(v, list) else str(v)
        rows.append(
            f"<tr><td class='m-key'>{html.escape(str(k))}</td>"
            f"<td class='m-val'><code>{html.escape(val_str)}</code></td></tr>"
        )
    return "\n".join(rows)


def generate_html_report(
    results: list[dict[str, Any]],
    out_path: str | Path,
    target_label: str = "",
    jurisdiction_name: str = "Global Multi-Jurisdiction Baseline (EU / CN / US)",
) -> Path:
    """Render a self-contained single-page HTML compliance verification report."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    overall = _aggregate_status(results)
    ov_label, ov_color, ov_bg = _status_badge(overall)
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    n_red = sum(1 for r in results if r.get("status") == "RED")
    n_yel = sum(1 for r in results if r.get("status") == "YELLOW")
    n_grn = sum(1 for r in results if r.get("status") == "GREEN")

    cards_html = []
    legal_rows_html = []
    for idx, res in enumerate(results, 1):
        st = res.get("status", "RED")
        badge_txt, color, bg = _status_badge(st)
        title = html.escape(str(res.get("title", res.get("probe", f"Probe {idx}"))))
        probe_id = html.escape(str(res.get("probe", "")))
        summary = html.escape(str(res.get("summary", "")))
        inp = html.escape(str(res.get("input", "")))
        legal_clause = html.escape(str(res.get("legal_clause", "See spec/JURISDICTION_PROFILES.md")))
        metrics_html = _format_metrics_rows(res.get("metrics", {}))

        legal_rows_html.append(
            f"<tr><td><code>{probe_id}</code></td>"
            f"<td>{legal_clause}</td>"
            f"<td><span class='badge-sm' style='color:{color};border:1px solid {color};background:{bg};'>{st}</span></td></tr>"
        )

        cards_html.append(f"""
        <section class="probe-card" style="border-left: 5px solid {color};">
          <div class="card-header">
            <div>
              <div class="probe-tag">VERIFICATION PROBE #{idx} · {probe_id}</div>
              <h3>{title}</h3>
            </div>
            <span class="badge" style="color:{color}; background:{bg}; border:1px solid {color};">{badge_txt}</span>
          </div>
          <div class="legal-line">Statutory / Regulatory Mapping: <strong>{legal_clause}</strong></div>
          <div class="summary-banner" style="background:{bg}; border:1px solid {color}40; color:#f8fafc;">
            <code>{summary}</code>
          </div>
          <div class="meta-line">Target Input: <code>{inp}</code></div>
          <table class="metrics-table">
            <thead><tr><th>Verification Metric</th><th>Measured Value</th></tr></thead>
            <tbody>
              {metrics_html}
            </tbody>
          </table>
        </section>
        """)

    raw_json_str = html.escape(json.dumps(results, indent=2, ensure_ascii=False))

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>视频流隐私合规验证报告 · vis-sov-audit</title>
<style>
  :root {{
    --bg: #0b1120;
    --panel: #111827;
    --border: #1f2937;
    --text: #e5e7eb;
    --muted: #9ca3af;
    --accent: #38bdf8;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.55;
    padding: 28px 18px 60px;
  }}
  .container {{ max-width: 1080px; margin: 0 auto; }}
  header {{
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
    border: 1px solid #334155;
    border-radius: 14px;
    padding: 26px 30px;
    margin-bottom: 22px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 16px;
  }}
  .brand {{ font-size: 12px; letter-spacing: 1.4px; color: var(--accent); text-transform: uppercase; font-weight: 700; }}
  h1 {{ margin: 6px 0 6px; font-size: 24px; color: #ffffff; }}
  .subtitle {{ color: var(--muted); font-size: 13px; }}
  .verdict-box {{
    padding: 12px 18px;
    border-radius: 10px;
    text-align: right;
    border: 1px solid {ov_color};
    background: {ov_bg};
  }}
  .verdict-label {{ font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: 1px; }}
  .verdict-value {{ font-size: 18px; font-weight: 800; color: {ov_color}; margin-top: 2px; }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
    gap: 14px;
    margin-bottom: 24px;
  }}
  .kpi {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 16px 18px;
  }}
  .kpi-num {{ font-size: 28px; font-weight: 800; }}
  .kpi-lbl {{ font-size: 12px; color: var(--muted); margin-top: 4px; }}
  .probe-card, .legal-box {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 20px 22px;
    margin-bottom: 18px;
  }}
  .card-header {{
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 10px;
  }}
  .probe-tag {{ font-size: 11px; color: var(--accent); font-weight: 700; letter-spacing: 0.8px; text-transform: uppercase; }}
  .probe-card h3, .legal-box h3 {{ margin: 3px 0 0; font-size: 18px; color: #f9fafb; }}
  .badge {{
    font-size: 12px;
    font-weight: 700;
    padding: 5px 12px;
    border-radius: 999px;
    white-space: nowrap;
  }}
  .badge-sm {{
    font-size: 11px;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 999px;
  }}
  .legal-line {{ font-size: 12.5px; color: #cbd5e1; margin-bottom: 10px; }}
  .summary-banner {{
    padding: 11px 14px;
    border-radius: 8px;
    font-size: 13px;
    margin-bottom: 10px;
    overflow-x: auto;
  }}
  .meta-line {{ font-size: 12px; color: var(--muted); margin-bottom: 12px; }}
  code {{ font-family: "Cascadia Code", "JetBrains Mono", Consolas, monospace; font-size: 12px; }}
  .metrics-table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }}
  .metrics-table th, .metrics-table td {{
    text-align: left;
    padding: 8px 10px;
    border-bottom: 1px solid var(--border);
  }}
  .metrics-table th {{ color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 0.6px; }}
  .m-key {{ color: #cbd5e1; width: 38%; }}
  .m-val {{ color: #f8fafc; word-break: break-all; }}
  details {{
    margin-top: 20px;
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 12px 16px;
  }}
  summary {{ cursor: pointer; color: var(--accent); font-size: 13px; font-weight: 600; }}
  pre {{ overflow-x: auto; font-size: 12px; color: #cbd5e1; margin-top: 10px; }}
  footer {{ margin-top: 26px; text-align: center; font-size: 12px; color: var(--muted); }}
  @media print {{
    body {{ background: #ffffff; color: #111827; padding: 10px; }}
    .probe-card, .legal-box, .kpi, header {{ border-color: #cbd5e1; background: #ffffff; color: #111827; }}
    .probe-card h3, .legal-box h3, h1, .m-val {{ color: #111827; }}
    .m-key {{ color: #334155; }}
  }}
</style>
</head>
<body>
<div class="container">
  <header>
    <div>
      <div class="brand">vis-sov-audit · Apache-2.0 Multi-Jurisdiction Compliance Verification Package</div>
      <h1>视频流隐私合规技术验证报告</h1>
      <div class="subtitle">
        Jurisdiction Profile: <strong>{html.escape(jurisdiction_name)}</strong><br/>
        Generated: {now_str} &nbsp;|&nbsp; Target: {html.escape(target_label or 'Multi-Probe Verification Suite')}
      </div>
    </div>
    <div class="verdict-box">
      <div class="verdict-label">Overall Verification Verdict</div>
      <div class="verdict-value">{ov_label}</div>
    </div>
  </header>

  <div class="kpi-grid">
    <div class="kpi"><div class="kpi-num">{len(results)}</div><div class="kpi-lbl">Probes Executed / 执行探针数</div></div>
    <div class="kpi"><div class="kpi-num" style="color:#ef4444;">{n_red}</div><div class="kpi-lbl">Critical Red Alerts / 高危红灯</div></div>
    <div class="kpi"><div class="kpi-num" style="color:#f59e0b;">{n_yel}</div><div class="kpi-lbl">Warnings / 风险黄灯</div></div>
    <div class="kpi"><div class="kpi-num" style="color:#10b981;">{n_grn}</div><div class="kpi-lbl">Passed / 合规绿灯</div></div>
  </div>

  <section class="legal-box">
    <h3>法域与合规条款映射总览 / Statutory & Regulatory Clause Mapping</h3>
    <table class="metrics-table" style="margin-top:12px;">
      <thead><tr><th>Probe</th><th>Mapped Legal / Regulatory Requirement</th><th>Verdict</th></tr></thead>
      <tbody>
        {''.join(legal_rows_html)}
      </tbody>
    </table>
  </section>

  {''.join(cards_html)}

  <details>
    <summary>展开完整机器可读 JSON 验证证据 / Raw JSON Verification Evidence</summary>
    <pre>{raw_json_str}</pre>
  </details>

  <footer>
    Generated locally by <strong>vis-sov-audit</strong> (Apache-2.0). Pure technical verification package — zero data uploaded.
  </footer>
</div>
</body>
</html>
"""
    out.write_text(html_doc, encoding="utf-8")
    return out
