import html
import os
import sqlite3
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from .ledger import history

app = FastAPI(title="Experiment Evidence Registry")


@app.get("/api/receipts")
def receipts():
    try:
        return history(Path(os.getenv("REGISTRY_DB", "runtime/registry.sqlite")))
    except sqlite3.OperationalError as exc:
        raise HTTPException(503, "Register a report before opening the dashboard.") from exc


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def dashboard():
    try:
        rows = receipts()
    except HTTPException:
        rows = []
    cards = []
    for row in rows:
        label = html.escape(row["project"].replace("-", " ").title())
        title = html.escape(row["status"].upper())
        checks = []
        for check in row["checks"]:
            value = "missing" if check["value"] is None else f"{check['value']:.4g}"
            bound = "≥" if check["op"] == "min" else "≤"
            checks.append(f"<li><span>{html.escape(check['metric'])}</span><b>{value}</b>"
                          f"<small>{bound} {check['threshold']:.4g}</small>"
                          f"<strong class=\"{check['status']}\">{check['status']}</strong></li>")
        cards.append(f"<article><div class=\"title\"><h2>{label}</h2><b class=\"{row['status']}\">{title}</b></div>"
                     f"<p>{html.escape(row['basis'])} · {html.escape(row['run'])}</p><ul>{''.join(checks)}</ul>"
                     f"<details><summary>Evidence fingerprints</summary><code>{row['source_sha256']}</code>"
                     f"<code>{row['policy_sha256']}</code></details></article>")
    body = "".join(cards) or "<p>Register an experiment report to populate the ledger.</p>"
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Experiment Evidence Registry</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f2f4f8;color:#1e2940;font:15px/1.5 "Segoe UI",sans-serif}}
header{{background:#1c304e;color:white;padding:30px max(20px,calc((100vw - 1050px)/2))}}
h1{{font-size:clamp(24px,5vw,40px);line-height:1.15;margin:0}}header p{{margin:8px 0;color:#dce7f3}}
header a{{color:white}}main{{max-width:1100px;padding:24px;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(390px,100%),1fr));gap:14px;margin:auto}}
article{{background:white;border:1px solid #d8e0ed;padding:17px;border-radius:10px}}.title,li{{display:flex;gap:9px;align-items:center}}
.title{{justify-content:space-between}}h2{{font-size:18px;margin:0}}article p,small{{color:#556781}}ul{{padding:0;list-style:none}}
li{{padding:7px 0;border-top:1px solid #e6edf5;flex-wrap:wrap}}li span{{flex:1;overflow-wrap:anywhere}}.pass{{color:#13673e}}.fail,.hold,.missing{{color:#9d331f}}
details{{margin-top:8px}}summary{{cursor:pointer}}code{{display:block;font-size:11px;overflow-wrap:anywhere}}
</style><header><h1>Experiment Evidence Registry</h1><p>Hashed benchmark receipts and reproducible release decisions.</p>
<a href="/docs">API tester</a></header><main>{body}</main></html>"""
