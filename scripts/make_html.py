#!/usr/bin/env python3
"""Compile build/jobs.csv into a single self-contained index.html browser (repo root)."""
import csv, json, html, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BUILD = ROOT / "build"
SRC = BUILD / "jobs.csv"
OUT = ROOT / "index.html"

# CSV columns that hold long-form text shown in the detail pane (in display order)
TEXT_FIELDS = [
    ("ShortDescriptionStr", "Summary"),
    ("ExternalDescriptionStr", "Description"),
    ("ExternalQualificationsStr", "Qualifications"),
    ("ExternalResponsibilitiesStr", "Responsibilities"),
    ("CorporateDescriptionStr", "About the company"),
]

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Oracle Jobs — {keyword}</title>
<style>
  :root {{ --bg:#0f1115; --panel:#171a21; --line:#262b36; --fg:#e6e8ec; --muted:#9aa3b2; --accent:#4a9eff; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; font:15px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
         background:var(--bg); color:var(--fg); }}
  header {{ position:sticky; top:0; background:var(--panel); border-bottom:1px solid var(--line);
            padding:14px 20px; z-index:10; }}
  h1 {{ margin:0 0 10px; font-size:18px; }}
  h1 span {{ color:var(--muted); font-weight:400; font-size:14px; }}
  .controls {{ display:flex; gap:10px; flex-wrap:wrap; }}
  input, select {{ background:var(--bg); color:var(--fg); border:1px solid var(--line);
                   border-radius:8px; padding:8px 10px; font-size:14px; }}
  input#q {{ flex:1; min-width:220px; }}
  .layout {{ display:grid; grid-template-columns:minmax(280px,380px) 1fr; gap:0;
             height:calc(100vh - 86px); }}
  @media (max-width:760px) {{ .layout {{ grid-template-columns:1fr; height:auto; }}
                              #detail {{ display:none; }} }}
  #list {{ overflow-y:auto; border-right:1px solid var(--line); }}
  .job {{ padding:12px 16px; border-bottom:1px solid var(--line); cursor:pointer; }}
  .job:hover {{ background:#1d212b; }}
  .job.active {{ background:#1f2735; border-left:3px solid var(--accent); padding-left:13px; }}
  .job .t {{ font-weight:600; }}
  .job .m {{ color:var(--muted); font-size:13px; margin-top:3px; }}
  .badge {{ display:inline-block; background:#243; color:#7fdca0; border-radius:4px;
            padding:1px 6px; font-size:11px; margin-left:6px; }}
  #detail {{ overflow-y:auto; padding:24px 32px; }}
  #detail h2 {{ margin:0 0 6px; }}
  #detail .meta {{ color:var(--muted); margin-bottom:6px; }}
  #detail a.apply {{ display:inline-block; margin:10px 0 18px; background:var(--accent);
                     color:#fff; text-decoration:none; padding:8px 16px; border-radius:8px; }}
  #detail section {{ margin-bottom:22px; }}
  #detail section h3 {{ font-size:13px; text-transform:uppercase; letter-spacing:.05em;
                        color:var(--muted); border-bottom:1px solid var(--line); padding-bottom:5px; }}
  #detail section .body {{ white-space:pre-wrap; }}
  .empty {{ color:var(--muted); padding:40px; text-align:center; }}
  .pills span {{ display:inline-block; background:#222733; border:1px solid var(--line);
                 border-radius:20px; padding:2px 10px; font-size:12px; margin:0 6px 6px 0; color:var(--muted); }}
</style>
</head>
<body>
<header>
  <h1>Oracle Jobs — {keyword} <span id="count"></span></h1>
  <div class="controls">
    <input id="q" type="search" placeholder="Search title, description, qualifications…" autofocus>
    <select id="cat"><option value="">All categories</option></select>
    <select id="loc"><option value="">All locations</option></select>
  </div>
</header>
<div class="layout">
  <div id="list"></div>
  <div id="detail"><div class="empty">Select a job to view details.</div></div>
</div>
<script id="data" type="application/json">{data}</script>
<script>
const JOBS = JSON.parse(document.getElementById('data').textContent);
const TEXT_FIELDS = {text_fields};
const $ = s => document.querySelector(s);
const listEl = $('#list'), detailEl = $('#detail');
let active = null;

function uniq(key) {{
  return [...new Set(JOBS.map(j => j[key]).filter(Boolean))].sort();
}}
for (const c of uniq('Category')) $('#cat').add(new Option(c, c));
for (const l of uniq('PrimaryLocation')) $('#loc').add(new Option(l, l));

function filtered() {{
  const q = $('#q').value.toLowerCase().trim();
  const cat = $('#cat').value, loc = $('#loc').value;
  return JOBS.filter(j => {{
    if (cat && j.Category !== cat) return false;
    if (loc && j.PrimaryLocation !== loc) return false;
    if (!q) return true;
    return (j._search || '').includes(q);
  }});
}}

function renderList() {{
  const rows = filtered();
  $('#count').textContent = `(${{rows.length}} of ${{JOBS.length}})`;
  listEl.innerHTML = '';
  for (const j of rows) {{
    const d = document.createElement('div');
    d.className = 'job';
    const hot = j.HotJobFlag === 'True' ? '<span class="badge">Hot</span>' : '';
    const trend = j.TrendingFlag === 'True' ? '<span class="badge">Trending</span>' : '';
    d.innerHTML = `<div class="t">${{esc(j.Title)}}${{hot}}${{trend}}</div>
      <div class="m">${{esc(j.PrimaryLocation || '')}} · ${{esc(j.Category || '')}}</div>`;
    d.onclick = () => select(j, d);
    listEl.appendChild(d);
  }}
}}

function select(j, el) {{
  if (active) active.classList.remove('active');
  active = el; el.classList.add('active');
  const pills = ['flex: Role','flex: Job Type','flex: Years','flex: Additional Info',
                 'WorkplaceType','flex: Does this position require a security clearance?']
    .map(k => j[k] ? `<span>${{esc(labelFor(k))}}: ${{esc(j[k])}}</span>` : '').join('');
  let secs = '';
  for (const [key,label] of TEXT_FIELDS) {{
    if (j[key]) secs += `<section><h3>${{esc(label)}}</h3><div class="body">${{esc(j[key])}}</div></section>`;
  }}
  detailEl.innerHTML = `
    <h2>${{esc(j.Title)}}</h2>
    <div class="meta">${{esc(j.PrimaryLocation||'')}} · ${{esc(j.Category||'')}} · Posted ${{esc((j.ExternalPostedStartDate||'').slice(0,10))}}</div>
    <div class="pills">${{pills}}</div>
    ${{j.JobUrl ? `<a class="apply" href="${{esc(j.JobUrl)}}" target="_blank" rel="noopener">View on careers.oracle.com →</a>` : ''}}
    ${{secs || '<div class="empty">No description text.</div>'}}`;
  detailEl.scrollTop = 0;
}}

function labelFor(k) {{ return k.replace('flex: ','').replace('Str',''); }}
function esc(s) {{ return (s==null?'':String(s)).replace(/[&<>"]/g, c => (
  {{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}}[c])); }}

// precompute search blob
for (const j of JOBS) {{
  j._search = [j.Title, j.PrimaryLocation, j.Category,
    j.ExternalDescriptionStr, j.ExternalQualificationsStr, j.ExternalResponsibilitiesStr,
    j.ShortDescriptionStr].join(' ').toLowerCase();
}}
['input','change'].forEach(ev => {{
  $('#q').addEventListener(ev, renderList);
  $('#cat').addEventListener(ev, renderList);
  $('#loc').addEventListener(ev, renderList);
}});
renderList();
</script>
</body>
</html>
"""


def main():
    with SRC.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    keyword = os.environ.get("KEYWORD", "SQL")
    data = json.dumps(rows, ensure_ascii=False)
    OUT.write_text(PAGE.format(
        keyword=html.escape(keyword),
        data=data,
        text_fields=json.dumps(TEXT_FIELDS),
    ), encoding="utf-8")
    print(f"Wrote {len(rows)} jobs -> {OUT}")


if __name__ == "__main__":
    main()
