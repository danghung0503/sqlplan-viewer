#!/usr/bin/env python3
"""Nhúng (lại) SVG từ assets/ vào các trang bài giảng.

Trong HTML, mỗi hình là một vùng đánh dấu:
    <!--svg:assets/plan-03a.svg--> ...nội dung cũ... <!--/svg-->
Script thay phần giữa hai dấu bằng nội dung file SVG hiện tại (chạy lại bao nhiêu lần cũng được),
nên sau khi chạy lại lab + plan2svg.py / charts.py / concepts.py chỉ cần:
    python3 lab/inline_svg.py
SVG nhúng thẳng (không dùng <img>) để theo giao diện sáng/tối của lesson.css.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAT = re.compile(r"<!--svg:([^>]+?)-->.*?<!--/svg-->", re.S)
MPAT = re.compile(r"<!--metrics:([^>]+?)-->.*?<!--/metrics-->", re.S)
RESULTS = {}
for f in sorted((ROOT / "lab" / "results").glob("*.json")):
    for sec in json.loads(f.read_text()):
        RESULTS[sec["label"]] = sec


def vn(n, dec=0):
    if n is None:
        return "–"
    s = f"{n:,.{dec}f}" if dec else f"{round(n):,}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def metrics_table(labels):
    """Bảng số đo thật, sinh từ lab/results/*.json (vùng <!--metrics:02a,02b-->)."""
    rows = []
    for lab in [x.strip() for x in labels.split(",")]:
        sec = RESULTS[lab]
        plans = sec["plans"] or [None]
        for i, p in enumerate(plans):
            reads = " + ".join(f"{k.replace('TRANSACTION_', '')} {vn(v['logical_reads'])}" for k, v in sec["tables"].items()
                               if v["logical_reads"] or k not in ("Worktable", "Workfile")) or "–"
            t = sec["times"][i] if i < len(sec["times"]) else {}
            ops = [o for o in p["ops"] if o["physical"] != "Compute Scalar"] if p else []
            top = next((o for o in ops if o["actual_rows"] is not None), None)
            if top and top["est_rows"] <= 1 and top["actual_rows"] <= 1:
                top = next((o for o in ops if ("Seek" in o["physical"] or "Scan" in o["physical"])
                            and o["actual_rows"] is not None), top)
            shape = " · ".join(dict.fromkeys(o["physical"] for o in ops))
            est = top["est_rows"] * (top["est_execs"] if top else 1) if top else None
            rows.append(
                f"<tr><td><code>{lab}{'' if i == 0 else f'_{i + 1}'}</code></td><td>{shape}</td>"
                f"<td class=\"num\">{reads}</td><td class=\"num\">{vn(t.get('cpu_ms'))}</td>"
                f"<td class=\"num\">{vn(t.get('elapsed_ms'))}</td>"
                f"<td class=\"num\">{vn(est, 2 if est is not None and est < 100 and est != int(est) else 0)} / {vn(top['actual_rows']) if top else '–'}</td>"
                f"<td class=\"num\">{vn(p['est_cost'], 4) if p else '–'}</td></tr>")
    head = ("<thead><tr><th>Demo</th><th>Toán tử chính (từ gốc plan)</th><th>Logical reads</th>"
            "<th>CPU ms</th><th>Elapsed ms</th><th>Dòng ước / thực</th><th>Cost ước tính</th></tr></thead>")
    return f'<div class="table-wrap"><table class="metrics">{head}<tbody>' + "".join(rows) + "</tbody></table></div>"

for page in sorted(ROOT.glob("*.html")):
    html = page.read_text()
    missing = []

    def sub(m):
        p = ROOT / m.group(1)
        if not p.exists():
            missing.append(m.group(1))
            return m.group(0)
        return f"<!--svg:{m.group(1)}-->\n{p.read_text().strip()}\n<!--/svg-->"

    new, n = PAT.subn(sub, html)
    new, k = MPAT.subn(lambda m: f"<!--metrics:{m.group(1)}-->{metrics_table(m.group(1))}<!--/metrics-->", new)
    page.write_text(new)
    print(f"{page.name}: {n} hình, {k} bảng số đo" + (f", THIẾU {missing}" if missing else ""))
