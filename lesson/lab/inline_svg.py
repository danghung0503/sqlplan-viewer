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


def _ratio(o):
    est = o["est_rows"] * (o["est_execs"] or 1)
    act = o["actual_rows"]
    return max(est, act, 1) / max(min(est, act), 1), est, act


def est_op(ops):
    """Toán tử đáng xem nhất cho cột ước/thực: lệch nhiều nhất; nếu không đâu lệch quá 2 lần thì lấy seek/scan nhiều dòng nhất."""
    cand = [o for o in ops if o["actual_rows"] is not None and o["physical"] != "Compute Scalar"]
    if not cand:
        return None
    worst = max(cand, key=lambda o: (_ratio(o)[0], o["actual_rows"]))
    if _ratio(worst)[0] >= 2:
        return worst
    io = [o for o in cand if "Seek" in o["physical"] or "Scan" in o["physical"] or "Lookup" in o["physical"]]
    return max(io or cand, key=lambda o: o["actual_rows"])


def metrics_table(labels):
    """Bảng số đo thật, sinh từ lab/results/*.json (vùng <!--metrics:02a,02b-->).
    Mỗi cột một con số; logical reads ghi tổng, chi tiết theo bảng ở dòng nhỏ bên dưới."""
    rows = []
    for lab in [x.strip() for x in labels.split(",")]:
        sec = RESULTS[lab]
        plans = sec["plans"] or [None]
        for i, p in enumerate(plans):
            tabs = [(k.replace("TRANSACTION_", ""), v["logical_reads"]) for k, v in sec["tables"].items()
                    if v["logical_reads"] or k not in ("Worktable", "Workfile")]
            tabs = [(k if not k.startswith("#") or len(k) < 20 else k.split("_")[0], n) for k, n in tabs]
            total = sum(n for _, n in tabs)
            sub = "<br>".join(f"{k} {vn(n)}" for k, n in tabs) if len(tabs) > 1 else (tabs[0][0] if tabs else "")
            reads = f'<b>{vn(total)}</b>' + (f'<span class="m-sub">{sub}</span>' if sub else "") if tabs else "–"
            t = sec["times"][i] if i < len(sec["times"]) else {}
            ops = p["ops"] if p else []
            o = est_op(ops)
            if o:
                r, est, act = _ratio(o)
                cls = ' class="m-bad"' if r >= 10 else ""
                estc = (f'<span{cls}>{vn(est, 1 if est < 10 and est != int(est) else 0)} / {vn(act)}</span>'
                        f'<span class="m-sub">{o["physical"]}</span>')
            else:
                estc = "–"
            shape = " · ".join(dict.fromkeys(o["physical"] for o in ops if o["physical"] != "Compute Scalar"))
            rows.append(
                f"<tr><td><code>{lab}{'' if i == 0 else f'_{i + 1}'}</code></td>"
                f'<td class="num">{reads}</td><td class="num">{vn(t.get("cpu_ms"))}</td>'
                f'<td class="num">{vn(t.get("elapsed_ms"))}</td><td class="num">{estc}</td>'
                f'<td class="num">{vn(p["est_cost"], 4) if p else "–"}</td>'
                f'<td class="m-shape">{shape or "–"}</td></tr>')
    head = ('<thead><tr><th>Demo</th><th class="num">Logical reads</th><th class="num">CPU (ms)</th>'
            '<th class="num">Elapsed (ms)</th><th class="num">Dòng ước / thực<span class="m-sub">tại toán tử</span></th>'
            '<th class="num">Cost ước tính</th><th>Toán tử trong plan</th></tr></thead>')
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
