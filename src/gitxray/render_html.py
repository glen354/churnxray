"""Self-contained, zero-CDN interactive HTML dashboard renderer for gitxray."""

from __future__ import annotations

import html
import json
from .analyzer import XrayReport


def render_html(report: XrayReport) -> str:
    """Render an XrayReport into a single standalone interactive HTML file."""
    payload = json.dumps(report.to_dict(), ensure_ascii=False).replace("</", "<\\/")
    repo_title = html.escape(report.repo_name)
    window_label = html.escape(f"since {report.since}" if report.since else "full history")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>gitxray · {repo_title}</title>
<style>
  :root {{
    --bg: #0b1020;
    --panel: #131a2e;
    --panel-2: #19223b;
    --border: #263252;
    --text: #e6ecf8;
    --muted: #93a3c7;
    --accent: #60a5fa;
    --good: #34d399;
    --warn: #fbbf24;
    --high: #fb923c;
    --crit: #f87171;
    --silo: #c084fc;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
    background: radial-gradient(circle at top right, #152142 0%, var(--bg) 52%);
    color: var(--text);
    line-height: 1.5;
  }}
  .wrap {{ max-width: 1180px; margin: 0 auto; padding: 28px 20px 60px; }}
  header {{
    display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between;
    gap: 12px; margin-bottom: 22px; border-bottom: 1px solid var(--border); padding-bottom: 16px;
  }}
  .brand {{ font-size: 1.55rem; font-weight: 700; letter-spacing: -0.02em; }}
  .brand span {{ color: var(--accent); }}
  .meta {{ color: var(--muted); font-size: 0.9rem; }}
  .kpis {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));
    gap: 12px; margin-bottom: 22px;
  }}
  .kpi {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
    padding: 14px 16px;
  }}
  .kpi .label {{ font-size: 0.78rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }}
  .kpi .value {{ font-size: 1.55rem; font-weight: 700; margin-top: 4px; }}
  .grid-2 {{
    display: grid; grid-template-columns: 1.35fr 1fr; gap: 16px; margin-bottom: 22px;
  }}
  @media (max-width: 900px) {{ .grid-2 {{ grid-template-columns: 1fr; }} }}
  .card {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 18px;
  }}
  .card h2 {{
    margin: 0 0 12px; font-size: 1rem; font-weight: 600; color: #f1f5ff;
    display: flex; align-items: center; justify-content: space-between;
  }}
  .sub {{ font-size: 0.8rem; color: var(--muted); font-weight: 400; }}
  .recs {{ margin: 0; padding-left: 18px; display: grid; gap: 10px; font-size: 0.92rem; }}
  .tabs {{ display: flex; flex-wrap: wrap; gap: 8px; margin-bottom: 14px; align-items: center; }}
  .tab {{
    background: var(--panel-2); color: var(--muted); border: 1px solid var(--border);
    border-radius: 8px; padding: 7px 13px; cursor: pointer; font-size: 0.88rem; font-weight: 500;
  }}
  .tab.active {{ background: var(--accent); color: #081022; border-color: var(--accent); }}
  .search {{
    margin-left: auto; background: var(--panel-2); border: 1px solid var(--border);
    color: var(--text); border-radius: 8px; padding: 7px 12px; font-size: 0.88rem; min-width: 210px;
  }}
  .table-wrap {{ overflow-x: auto; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
  th, td {{ padding: 10px 10px; text-align: left; border-bottom: 1px solid rgba(38,50,82,0.7); }}
  th {{ color: var(--muted); font-weight: 600; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.03em; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  code.path {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 0.82rem; color: #dbeafe; }}
  .badge {{
    display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.72rem; font-weight: 700;
  }}
  .sev-CRITICAL {{ background: rgba(248,113,113,0.18); color: var(--crit); }}
  .sev-HIGH {{ background: rgba(251,146,60,0.18); color: var(--high); }}
  .sev-MEDIUM {{ background: rgba(96,165,250,0.18); color: var(--accent); }}
  .sev-LOW {{ background: rgba(52,211,153,0.18); color: var(--good); }}
  .silo-tag {{ background: rgba(192,132,252,0.18); color: var(--silo); margin-left: 6px; }}
  .bar-bg {{
    width: 96px; height: 8px; background: var(--panel-2); border-radius: 999px;
    overflow: hidden; display: inline-block; vertical-align: middle; margin-right: 6px;
  }}
  .bar-fill {{ height: 100%; border-radius: 999px; }}
  svg#chart {{ width: 100%; height: 290px; display: block; }}
  .tooltip {{
    position: fixed; pointer-events: none; background: #0f172a; border: 1px solid var(--border);
    padding: 8px 10px; border-radius: 8px; font-size: 0.78rem; color: var(--text);
    box-shadow: 0 10px 25px rgba(0,0,0,0.45); opacity: 0; transition: opacity 0.12s ease; z-index: 20;
  }}
  .empty {{ color: var(--muted); padding: 18px 0; font-size: 0.9rem; }}
  footer {{ margin-top: 28px; color: var(--muted); font-size: 0.8rem; text-align: center; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <div class="brand">git<span>xray</span> · {repo_title}</div>
      <div class="meta">Forensic repository report · {window_label}</div>
    </div>
    <div class="meta" id="grade-pill"></div>
  </header>

  <section class="kpis" id="kpis"></section>

  <section class="grid-2">
    <div class="card">
      <h2>Hotspot Radar <span class="sub">X: commits · Y: LOC · size: risk score</span></h2>
      <svg id="chart" viewBox="0 0 600 290" role="img" aria-label="Hotspot scatter chart"></svg>
    </div>
    <div class="card">
      <h2>Recommended Actions <span class="sub">auto-detected</span></h2>
      <ul class="recs" id="recs"></ul>
    </div>
  </section>

  <section class="card">
    <div class="tabs">
      <button class="tab active" data-tab="hotspots">Hotspots</button>
      <button class="tab" data-tab="silos">Knowledge Silos</button>
      <button class="tab" data-tab="couplings">Temporal Coupling</button>
      <button class="tab" data-tab="authors">Contributors</button>
      <input class="search" id="search" type="search" placeholder="Filter by path or author…" />
    </div>
    <div class="table-wrap" id="table-container"></div>
  </section>

  <footer>Generated offline by <strong>gitxray</strong> · Zero external dependencies</footer>
</div>
<div class="tooltip" id="tooltip"></div>

<script>
const REPORT = {payload};
const sevColor = (s) => ({{
  CRITICAL: '#f87171', HIGH: '#fb923c', MEDIUM: '#60a5fa', LOW: '#34d399'
}}[s] || '#60a5fa');
const esc = (str) => String(str).replace(/[&<>"']/g, m => ({{
  '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'
}}[m]));

function renderKpis() {{
  const h = REPORT.health;
  const gColor = h.total_commits === 0 ? 'var(--muted)' : (h.health_score >= 80 ? 'var(--good)' : (h.health_score >= 60 ? 'var(--warn)' : 'var(--crit)'));
  document.getElementById('grade-pill').innerHTML =
    `<span style="color:${{gColor}};font-weight:700;font-size:1.05rem;">Health Grade ${{esc(h.grade)}} (${{h.health_score}}/100)</span>`;
  const items = [
    ['Health Score', `${{h.health_score}}/100`, gColor],
    ['Bus Factor', h.bus_factor, h.bus_factor <= 1 && h.unique_authors > 1 ? 'var(--crit)' : 'var(--text)'],
    ['Commits', h.total_commits, 'var(--text)'],
    ['Authors', h.unique_authors, 'var(--text)'],
    ['Silo Files', REPORT.silos.length, REPORT.silos.length ? 'var(--silo)' : 'var(--good)'],
    ['Weekend Rate', `${{Math.round(h.weekend_ratio * 100)}}%`, h.weekend_ratio >= 0.25 ? 'var(--warn)' : 'var(--text)'],
  ];
  document.getElementById('kpis').innerHTML = items.map(([label, val, color]) => `
    <div class="kpi">
      <div class="label">${{esc(label)}}</div>
      <div class="value" style="color:${{color}}">${{esc(val)}}</div>
    </div>
  `).join('');
}}

function renderRecs() {{
  document.getElementById('recs').innerHTML = REPORT.recommendations
    .map(r => `<li>${{esc(r)}}</li>`).join('');
}}

function renderChart() {{
  const svg = document.getElementById('chart');
  const tip = document.getElementById('tooltip');
  const data = REPORT.hotspots || [];
  if (!data.length) {{
    svg.innerHTML = '<text x="300" y="145" text-anchor="middle" fill="#93a3c7" font-size="14">No hotspots in selected window</text>';
    return;
  }}
  const padL = 52, padR = 24, padT = 20, padB = 38;
  const W = 600, H = 290;
  const maxC = Math.max(...data.map(d => d.commits), 1);
  const maxL = Math.max(...data.map(d => d.loc), 1);
  const xPos = c => padL + (c / maxC) * (W - padL - padR);
  const yPos = l => H - padB - (l / maxL) * (H - padT - padB);

  let out = '';
  for (let i = 0; i <= 4; i++) {{
    const y = padT + (i / 4) * (H - padT - padB);
    const val = Math.round(maxL * (1 - i / 4));
    out += `<line x1="${{padL}}" y1="${{y}}" x2="${{W - padR}}" y2="${{y}}" stroke="#263252" stroke-dasharray="3 4" />`;
    out += `<text x="${{padL - 8}}" y="${{y + 4}}" text-anchor="end" fill="#93a3c7" font-size="10">${{val}}</text>`;
  }}
  out += `<text x="${{(padL + W - padR) / 2}}" y="${{H - 8}}" text-anchor="middle" fill="#93a3c7" font-size="11">Commits (${{maxC}} max)</text>`;
  out += `<text x="14" y="${{H / 2}}" text-anchor="middle" fill="#93a3c7" font-size="11" transform="rotate(-90 14 ${{H / 2}})">LOC</text>`;

  data.forEach((d, idx) => {{
    const cx = xPos(d.commits);
    const cy = yPos(d.loc);
    const r = 6 + (d.risk_score / 100) * 14;
    const col = sevColor(d.severity);
    out += `<circle class="pt" data-idx="${{idx}}" cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="${{r.toFixed(1)}}" fill="${{col}}" fill-opacity="0.72" stroke="${{col}}" stroke-width="1.5" style="cursor:pointer" />`;
  }});
  svg.innerHTML = out;

  svg.querySelectorAll('.pt').forEach(el => {{
    el.addEventListener('mousemove', e => {{
      const d = data[Number(el.dataset.idx)];
      tip.innerHTML = `<strong>${{esc(d.path)}}</strong><br/>Risk: ${{d.risk_score.toFixed(1)}} (${{d.severity}})<br/>Commits: ${{d.commits}} · LOC: ${{d.loc}} · Churn: ${{d.churn}}Δ<br/>Top author: ${{esc(d.top_author)}} (${{Math.round(d.top_author_share * 100)}}%)`;
      tip.style.opacity = '1';
      tip.style.left = (e.clientX + 14) + 'px';
      tip.style.top = (e.clientY + 14) + 'px';
    }});
    el.addEventListener('mouseleave', () => {{ tip.style.opacity = '0'; }});
  }});
}}

let activeTab = 'hotspots';
let query = '';

function renderTable() {{
  const box = document.getElementById('table-container');
  const q = query.trim().toLowerCase();

  if (activeTab === 'hotspots') {{
    const rows = REPORT.hotspots.filter(r => !q || r.path.toLowerCase().includes(q) || r.top_author.toLowerCase().includes(q));
    if (!rows.length) {{ box.innerHTML = '<div class="empty">No matching hotspots.</div>'; return; }}
    box.innerHTML = `<table><thead><tr>
      <th>File</th><th>Severity</th><th>Risk</th><th class="num">Commits</th><th class="num">LOC</th><th class="num">Churn</th><th>Top Author</th>
    </tr></thead><tbody>${{rows.map(r => `<tr>
      <td><code class="path">${{esc(r.path)}}</code>${{r.is_silo ? '<span class="badge silo-tag">SILO</span>' : ''}}</td>
      <td><span class="badge sev-${{r.severity}}">${{r.severity}}</span></td>
      <td><span class="bar-bg"><span class="bar-fill" style="width:${{r.risk_score}}%;background:${{sevColor(r.severity)}}"></span></span>${{r.risk_score.toFixed(1)}}</td>
      <td class="num">${{r.commits}}</td>
      <td class="num">${{r.loc}}</td>
      <td class="num">${{r.churn}}Δ</td>
      <td>${{esc(r.top_author)}} (${{Math.round(r.top_author_share * 100)}}%)</td>
    </tr>`).join('')}}</tbody></table>`;
  }} else if (activeTab === 'silos') {{
    const rows = REPORT.silos.filter(r => !q || r.path.toLowerCase().includes(q) || r.top_author.toLowerCase().includes(q));
    if (!rows.length) {{ box.innerHTML = '<div class="empty">No single-author knowledge silos detected.</div>'; return; }}
    box.innerHTML = `<table><thead><tr>
      <th>File</th><th>Owner</th><th class="num">Ownership</th><th class="num">Commits</th><th class="num">Risk</th>
    </tr></thead><tbody>${{rows.map(r => `<tr>
      <td><code class="path">${{esc(r.path)}}</code></td>
      <td>${{esc(r.top_author)}}</td>
      <td class="num">${{Math.round(r.top_author_share * 100)}}%</td>
      <td class="num">${{r.commits}}</td>
      <td class="num">${{r.risk_score.toFixed(1)}}</td>
    </tr>`).join('')}}</tbody></table>`;
  }} else if (activeTab === 'couplings') {{
    const rows = REPORT.couplings.filter(r => !q || r.file_a.toLowerCase().includes(q) || r.file_b.toLowerCase().includes(q));
    if (!rows.length) {{ box.innerHTML = '<div class="empty">No strong temporal coupling detected.</div>'; return; }}
    box.innerHTML = `<table><thead><tr>
      <th>File A</th><th>File B</th><th class="num">Coupling</th><th class="num">Shared</th><th class="num">Jaccard</th>
    </tr></thead><tbody>${{rows.map(r => `<tr>
      <td><code class="path">${{esc(r.file_a)}}</code></td>
      <td><code class="path">${{esc(r.file_b)}}</code></td>
      <td class="num">${{Math.round(r.coupling_ratio * 100)}}%</td>
      <td class="num">${{r.shared_commits}}x</td>
      <td class="num">${{r.jaccard.toFixed(2)}}</td>
    </tr>`).join('')}}</tbody></table>`;
  }} else {{
    const rows = REPORT.authors.filter(r => !q || r.name.toLowerCase().includes(q));
    if (!rows.length) {{ box.innerHTML = '<div class="empty">No matching contributors.</div>'; return; }}
    box.innerHTML = `<table><thead><tr>
      <th>Contributor</th><th class="num">Commits</th><th class="num">Share</th><th class="num">Lines Changed</th>
    </tr></thead><tbody>${{rows.map(r => `<tr>
      <td>${{esc(r.name)}}</td>
      <td class="num">${{r.commits}}</td>
      <td class="num">${{Math.round(r.share * 100)}}%</td>
      <td class="num">${{r.lines_changed}}Δ</td>
    </tr>`).join('')}}</tbody></table>`;
  }}
}}

document.querySelectorAll('.tab').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('.tab').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    activeTab = btn.dataset.tab;
    renderTable();
  }});
}});
document.getElementById('search').addEventListener('input', e => {{
  query = e.target.value;
  renderTable();
}});

renderKpis();
renderRecs();
renderChart();
renderTable();
</script>
</body>
</html>
"""
