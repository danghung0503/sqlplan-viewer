#!/usr/bin/env python3
"""Sinh 4 trang bài giảng (mục lục + 3 phần) từ nội dung dưới đây và số đo trong results/.

  python3 build_lesson.py && python3 inline_svg.py

Mọi con số trong lời giảng lấy qua hàm N()/E()/T() từ results/*.json hoặc out/*.out của lần chạy
lab gần nhất trên bản sao RECONCILIATION (TUNING_LAB.recon.*), nên chạy lại lab thì chữ tự khớp số.
Thuật ngữ: lần đầu ghi Việt (Anh), sau đó dùng một tên — xem bảng thuật ngữ ở trang mục lục.
"""
import json
import re
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
NO_WRITE = __name__ != "__main__"
ROOT = HERE.parent
RES = {}
for _p in sorted((HERE / "results").glob("*.json")):
    for _s in json.loads(_p.read_text()):
        RES[_s["label"]] = _s


def vn(n, dec=0):
    if dec and abs(n - round(n)) > 1e-9:
        s = f"{n:,.{dec}f}"
    else:
        s = f"{round(n):,}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def N(label, table=None):
    """logical reads (tổng hoặc của một bảng) của một demo."""
    t = RES[label]["tables"]
    if table:
        return vn(next(v["logical_reads"] for k, v in t.items() if k.endswith(table)))
    return vn(sum(v["logical_reads"] for v in t.values()))


def T(label, kind="elapsed_ms"):
    return vn(RES[label]["times"][0][kind])


def OP(label, phys, i=0):
    return [o for o in RES[label]["plans"][0]["ops"] if o["physical"] == phys][i]


def E(label, phys, i=0, dec=0):
    """'ước X / thực Y' của một toán tử."""
    o = OP(label, phys, i)
    return f"ước {vn(o['est_rows'], dec or (1 if o['est_rows'] < 100 else 0))} / thực {vn(o['actual_rows'])}"


def OUT(name):
    return (HERE / "out" / f"{name}.out").read_text()


def sec_lines(name, label):
    txt = OUT(name).split(f"### {label} ")[1].split("###")[0]
    return [ln.split() for ln in txt.splitlines() if ln.strip() and not ln.startswith((" ", "Table", "SQL", "<"))]


def fig(name, caption):
    return f'<figure><div class="canvas"><!--svg:assets/{name}.svg--><!--/svg--></div><figcaption>{caption}</figcaption></figure>'


def plan(label, caption=None):
    return fig("plan-" + label, caption or f"Actual plan, từ <code>lab/plans/{label}.sqlplan</code>")


def metrics(labels):
    return f'<!--metrics:{labels}--><!--/metrics-->'


def code(sql):
    return f'<pre><code class="language-sql">{escape(sql.strip())}</code></pre>'


KW = ["ON", "LEFT JOIN", "CROSS APPLY", "GROUP BY", "ORDER BY", "FROM", "WHERE", "JOIN", "OPTION", "OFFSET", "AND", "UNION ALL"]


def fmt_sql(sql, width=64):
    """Xuống dòng SQL theo mệnh đề để khối code không tràn ngang (không đụng chuỗi trong nháy)."""
    out_stmts = []
    for stmt in [s for s in re.split(r";\s*\n", sql.strip()) if s.strip()]:
        s = re.sub(r"\s+", " ", stmt.strip().rstrip(";"))
        if len(s) <= width:
            out_stmts.append(s + ";")
            continue
        lines, cur, depth, i, q = [], "", 0, 0, False
        while i < len(s):
            ch = s[i]
            if ch == "'":
                q = not q
            if not q:
                hit = next((k for k in KW if s.startswith(k + " ", i) and (i == 0 or s[i - 1] in " (")), None)
                if hit and cur.strip():
                    prev = cur.rstrip()
                    skip = (hit == "JOIN" and prev.endswith(("LEFT", "INNER"))) or \
                           (hit == "AND" and re.search(r"BETWEEN [^ ]+ $", cur)) or \
                           (hit == "FROM" and depth > 0 and len(cur) < 40) or \
                           (hit == "AND" and len(cur) < 30) or \
                           (hit == "ON" and len(cur) < 40)
                    if not skip:
                        lines.append(cur.rstrip())
                        cur = "  " * depth + ("  " if hit in ("AND", "ON") else "")
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth = max(0, depth - 1)
                if ch == "," and depth == 0 and len(cur) > width - 12:
                    lines.append(cur + ",")
                    cur = "       "
                    i += 2 if s[i + 1:i + 2] == " " else 1
                    continue
            cur += ch
            i += 1
        lines.append(cur.rstrip())
        out_stmts.append("\n".join(lines) + ";")
    return "\n".join(out_stmts)


SQL = {}
DISCARD_VARS = re.compile(r"((?:\bSELECT(?:\s+TOP\s+\d+)?|,)\s*)@\w+\s*=\s*", re.I)
for _f in sorted(HERE.glob("[01][0-9]_*.sql")):
    for _m in re.finditer(r"PRINT '### (\S+) \|[^\n]*\n(.*?)(?=PRINT '###|\Z)", _f.read_text(), re.S):
        _mm = re.search(r"SET STATISTICS XML ON;\s*\n(.*?)\n\s*SET STATISTICS XML OFF", _m.group(2), re.S)
        if _mm:
            # lab gán kết quả vào biến (SELECT @a = col) để không tính thời gian trả dòng về client;
            # trang hiển thị SELECT thường cho dễ đọc — plan giống nhau
            SQL[_m.group(1)] = DISCARD_VARS.sub(r"\1", _mm.group(1))
TITLES = __import__("plan2svg").FIGS


def metline(label):
    """Một dòng số đo ngay dưới plan: reads · CPU · elapsed · cost · ước/thực."""
    s = RES[label]
    parts = []
    reads = [f"{k.replace('TRANSACTION_', '')} {vn(v['logical_reads'])}" for k, v in s["tables"].items() if v["logical_reads"]]
    if reads:
        parts.append("<b>logical reads</b> " + " + ".join(reads))
    if s["times"]:
        parts.append(f"CPU {vn(s['times'][0]['cpu_ms'])} ms")
        parts.append(f"elapsed {vn(s['times'][0]['elapsed_ms'])} ms")
    if s["plans"]:
        p = s["plans"][0]
        parts.append(f"cost {vn(p['est_cost'], 4)}")
        ops = [o for o in p["ops"] if ("Seek" in o["physical"] or "Scan" in o["physical"]) and o["actual_rows"] is not None]
        if ops:
            o = max(ops, key=lambda o: o["actual_rows"])
            parts.append(f"{o['physical']}: ước {vn(o['est_rows'] * o['est_execs'], 1 if o['est_rows'] < 100 else 0)} / thực {vn(o['actual_rows'])} dòng")
    return '<p class="v-m">' + " · ".join(parts) + "</p>"


def variant(label, note, title=None):
    title = title or TITLES.get(label, "")
    has_plan = (ROOT / "assets" / f"plan-{label}.svg").exists()
    pl = (f'<figure class="v-plan"><div class="canvas"><!--svg:assets/plan-{label}.svg--><!--/svg--></div>'
          f'<figcaption>Actual plan {label} — đọc từ phải sang trái, như SSMS</figcaption></figure>') if has_plan else ""
    return (f'<section class="variant" id="v-{label}"><h4 class="v-t"><code>{label}</code> · {title}</h4>'
            f'{code(fmt_sql(SQL[label]))}{pl}{metline(label)}<p class="v-note">{note}</p></section>')


def plan_w(label):
    f = ROOT / "assets" / f"plan-{label}.svg"
    if not f.exists():
        return 0
    m = re.search(r'width="(\d+(?:\.\d+)?)"', f.read_text()[:400])
    return float(m.group(1)) if m else 0


def demo(goal, variants, lesson, setup=None, pairs=(), mech=None, show=2):
    """Mỗi biến thể là một khối: tiêu đề → đúng câu lệnh → plan ngay dưới → số đo → nhận xét.
    Cặp trong `pairs` đặt cạnh nhau (2 cột khi đủ rộng) và có bảng so số đo ngay sau.
    Chỉ `show` khối đầu (một cặp tính là một khối) hiện sẵn; phần còn lại thu vào “Xem thêm biến thể”."""
    v = {x[0]: x for x in variants}
    first = {a: b for a, b in pairs}
    second = {b for a, b in pairs}
    h = f'<div class="demo"><p class="step">Mục tiêu</p><p>{goal}</p>'
    if setup:
        h += f'<p class="step">Khai báo dùng chung cho các câu dưới</p>{code(setup)}'
    units = []
    for x in variants:
        lab = x[0]
        if lab in second:
            continue
        if lab in first:
            b = first[lab]
            narrow = all(plan_w(k) <= 560 for k in (lab, b))
            units.append(([lab, b], f'<div class="{"pair" if narrow else "pair pair-stack"}">{variant(*x)}{variant(*v[b])}</div>'
                                    f'<p class="step">So sánh {lab} ↔ {b}</p>{metrics(lab + "," + b)}'))
        else:
            units.append(([lab], variant(*x)))
    h += "".join(u for _, u in units[:show])
    rest = units[show:]
    if rest:
        labs = ", ".join(l for ls, _ in rest for l in ls)
        n = sum(len(ls) for ls, _ in rest)
        h += f'<details class="more-var"><summary>Xem thêm {n} biến thể ({labs})</summary>' + "".join(u for _, u in rest) + '</details>'
    if mech:
        h += f'<p class="step">Nhìn chung</p>{mech}'
    return h + f'<p class="step">Bài học</p><p>{lesson}</p></div>'


def quiz(items):
    return '<h3 class="quiz-h">Tự kiểm tra</h3><div class="quiz">' + ''.join(
        f'<details><summary>{escape(q)}</summary><p>{a}</p></details>' for q, a in items) + '</div>'


def h2(id, title, t=None, extra=False):
    attr = ' data-extra' if extra else ''  # t: mốc video, giữ để đối chiếu, không in ra trang
    return f'<h2 id="{id}"{attr}>{title}</h2>'


def h3(id, title, t=None, extra=False):
    attr = ' data-extra' if extra else ''  # t: mốc video, giữ để đối chiếu, không in ra trang
    return f'<h3 id="{id}"{attr}>{title}</h3>'


def predict(q, a):
    """Câu hỏi để người học đoán trước, đáp án ẩn tới khi bấm."""
    return (f'<div class="predict"><p class="step">Đoán trước</p><p>{q}</p>'
            f'<details><summary>Xem kết quả</summary>{a}</details></div>')


def sim(kind, title, question, data):
    """Khối mô phỏng tương tác (assets/sims.js); data là số đo thật nhúng dạng JSON."""
    return (f'<div class="sim" data-sim="{kind}" data-json="{escape(json.dumps(data, ensure_ascii=False))}">'
            f'<p class="sim-t">Mô phỏng · {title}</p><p class="sim-q">{question}</p></div>')


_SP = "{http://schemas.microsoft.com/sqlserver/2004/07/showplan}"


def RT(label, phys, attr):
    """Tổng một bộ đếm runtime (ActualRows, ActualRowsRead, ActualExecutions…) của toán tử đầu tiên có PhysicalOp = phys."""
    for op in ET.parse(HERE / "plans" / f"{label}.sqlplan").getroot().iter(_SP + "RelOp"):
        if op.get("PhysicalOp") == phys:
            rt = op.find(_SP + "RunTimeInformation")
            return sum(int(t.get(attr, 0)) for t in rt.findall(_SP + "RunTimeCountersPerThread"))
    raise KeyError((label, phys))


def reads(label):
    return sum(v["logical_reads"] for v in RES[label]["tables"].values())


def callout(kind, title, body):
    return f'<aside class="callout {kind}"><span class="tag">{title}</span>{body}</aside>'


def summary(lines):
    return '<div class="tldr"><p class="tldr-t">Tóm tắt phần này</p><ul>' + ''.join(f'<li>{x}</li>' for x in lines) + '</ul></div>'


def table(head, rows, cls=""):
    h = "".join(f"<th>{x}</th>" for x in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="table-wrap"><table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


NAV = [('lesson-query-tuning.html', 'Mục lục và cách đọc'),
       ('lesson-query-tuning-0-nen.html', 'Phần 0. Cách thực thi query trong SQL Server'),
       ('lesson-query-tuning-1-index.html', 'Phần 1. Cấu trúc lưu trữ và index'),
       ('lesson-query-tuning-2-plan.html', 'Phần 2. Query optimizer và execution plan'),
       ('lesson-query-tuning-3-stats.html', 'Phần 3. Statistics, đơn vị thực thi và quy trình tuning')]
HEAD = '''<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{title}</title><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&family=Literata:ital,opsz,wght@0,7..72,400;0,7..72,600&family=JetBrains+Mono:wght@400;600&display=swap&subset=vietnamese">
<link rel="stylesheet" href="assets/lesson.css"><script src="assets/theme.js"></script><link rel="stylesheet" href="assets/sqltuning.css?v=3"></head>
<body data-slug="sql-tuning-{part}"><header class="bar"><button class="nav-toggle" type="button" aria-expanded="false" aria-controls="course">Mục lục</button><a class="brand" href="lesson-query-tuning.html">Tuning query SQL Server <span>{brand}</span></a><span class="spacer"></span><button class="toc-btn" type="button" aria-expanded="false">Trên trang này</button><a class="back" href="lesson-query-tuning.html">Mục lục khoá →</a></header>
<div class="shell"><nav class="course" id="course" aria-label="Các phần"><h2>Bài giảng</h2><ul>{links}</ul></nav><article>
'''
FOOT = '''</article><aside class="toc" aria-label="Trên trang này"><h2>Trên trang này</h2><ol></ol></aside></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/highlight.min.js"></script><script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/languages/sql.min.js"></script><script>window.hljs && hljs.highlightAll();</script><script src="assets/sqltuning.js?v=3"></script><script src="assets/sims.js"></script></body></html>
'''
SOURCE = ('<div class="source">Mọi số đo chạy thật trên <b>bản sao dữ liệu đối soát</b> <code>TUNING_LAB.recon.*</code> '
          '(sao từ DB <code>RECONCILIATION</code>, SQL Server 2022 trên mini PC); bảng số đo sinh từ <code>lab/results/*.json</code>, plan từ <code>lab/plans/*.sqlplan</code>. '
          'Logical reads ổn định giữa các lần chạy; CPU/elapsed dao động theo tải máy dùng chung. Không có giá trị nghiệp vụ từng dòng trong bài: mã giao dịch hiển thị dạng <code>FT26…***</code>.</div>')



# ---- Lõi / nâng cao (2026-12-14): mục nâng cao thu gọn mặc định, lộ trình đọc nhanh chỉ gồm phần lõi
ADV_H2 = {"extent-iam", "heap-rid", "aggregate", "correlated-cte", "row-goal-napas", "temp-table-var"}
ADV_H3 = {"vi-sao-slot-array", "page-that", "chi-phi-ghi", "auto-update"}


def _words(h):
    t = re.sub(r"<svg.*?</svg>|<pre.*?</pre>|<table.*?</table>", " ", h, flags=re.S)
    return len(re.sub(r"<[^>]+>", " ", t).split())


def mark_levels(content):
    """Bọc phần thân của mục nâng cao (h2 tới h2 kế; h3 tới h2/h3 kế) trong <details>; tiêu đề vẫn hiện để mục lục và link giữ nguyên."""
    parts = re.split(r'(?=<h2 id=")|(?=<h3 id=")', content)
    out, i = [], 0
    while i < len(parts):
        p = parts[i]
        m = re.match(r'<(h[23]) id="([^"]+)"([^>]*)>(.*?)</\1>', p, re.S)
        if m and ((m.group(1) == "h2" and m.group(2) in ADV_H2) or (m.group(1) == "h3" and m.group(2) in ADV_H3)):
            tag, hid = m.group(1), m.group(2)
            body = p[m.end():]
            # h2 nâng cao nuốt luôn các h3 con
            while tag == "h2" and i + 1 < len(parts) and parts[i + 1].startswith('<h3 id="'):
                i += 1
                body += parts[i]
            mins = max(1, round(_words(body) / 200))
            head = f'<{tag} id="{hid}"{m.group(3)} data-adv>{m.group(4)}</{tag}>'
            out.append(head + f'<details class="adv"><summary>Nâng cao — mở để đọc (~{mins} phút)</summary>{body}</details>')
        else:
            out.append(p)
        i += 1
    return "".join(out)

def page(slug, part, title, lead, content):
    if NO_WRITE:  # build_slides.py import file này chỉ để lấy số đo / câu SQL
        return
    links = ''.join(f'<li{" class=\"here\"" if href == slug else ""}><a href="{href}">{label}</a></li>' for href, label in NAV)
    brand = f"· Phần {part}" if part else ""
    kicker = (f'<p class="kicker"><b>Phần {part} / 3</b><span>SQL Server 2022 · T-SQL</span><span>Dữ liệu đối soát thật</span></p>' if part
              else '<p class="kicker"><b>Bài giảng SQL Server 2022</b><span>T-SQL · lab trên dữ liệu đối soát</span></p>')
    html = (HEAD.format(title=title, part=part or "toc", brand=brand, links=links) + kicker + f'<h1>{title}</h1><p class="lead">{lead}</p>'
            + (SOURCE if part else "") + mark_levels(content) + FOOT)
    (ROOT / slug).write_text(html)


# =============================================================== số liệu dùng nhiều lần
def _w(label):
    m = re.findall(r"CPU time = (\d+) ms,\s+elapsed time = (\d+) ms", OUT("05_selectivity").split(f"### {label} ")[1].split("###")[0])
    return [vn(int(x)) for x in m[-1]]


W1, W2 = _w("05w1"), _w("05w2")


def _ratio(a, b):
    return vn(int(a.replace('.', '')) / int(b.replace('.', '')), 1)

WP = {r[0]: r for r in sec_lines("05_selectivity", "05w3")}
SZ = {r[0]: r for r in sec_lines("04_include_heap", "04s")}
LV = {(r[0], r[1], r[2]): r for r in sec_lines("01_btree_structure", "01b") if len(r) == 8}
PK0 = LV[("TRANSACTION_COMPARE_DETAIL", "PK_TRANSACTION_COMPARE_DETAIL", "0")]
PK1 = LV[("TRANSACTION_COMPARE_DETAIL", "PK_TRANSACTION_COMPARE_DETAIL", "1")]
ROOTP = [r for r in sec_lines("01_btree_structure", "01c") if r[0].isdigit()][0]
REALH = [r for r in sec_lines("01_btree_structure", "01p") if r[1].startswith("(")][0]
G = {k: [r for r in sec_lines("01_btree_structure", k) if r[1].startswith("(")][0] for k in ("01g0", "01g1", "01g3", "01g4", "01g5", "01h0", "01h1")}
GWAIT = re.search(r"### 01g4 \| sau ghost cleanup \(cho (\d+) s\)", OUT("01_btree_structure")).group(1)
TIP = {}
for _k, _s in RES.items():
    m = re.match(r"03t_(\d+)_auto", _k)
    if m:
        TIP[int(m.group(1))] = "seek" if any(o["physical"] == "Key Lookup" for o in _s["plans"][0]["ops"]) else "scan"
TIP_SEEK = max(k for k, v in TIP.items() if v == "seek")
TIP_SCAN = min(k for k, v in TIP.items() if v == "scan")
HIST = [r for r in sec_lines("13_statistics", "13h") if len(r) == 5 and r[0].isdigit()]
HIST_V = [r for r in sec_lines("13_statistics", "13vh") if len(r) == 4]
STAT_A = sec_lines("13_statistics", "13b")
STAT_U = [r for r in sec_lines("13_statistics", "13u") if r[0].startswith("_WA")]
STAT_G = sec_lines("13_statistics", "13g")
STAT_V = [r for r in sec_lines("13_statistics", "13v") if r[0] == "IX_CMP_DETAIL_COMPARE"]

# =============================================================== PHẦN 0
_ct = lambda l: next(iter(RES[l]["tables"].values()))
p0 = summary([
    "Một câu SQL đi qua parse → optimizer (dựa vào statistics, plan cache) → execution engine → storage engine → buffer pool; mỗi phần của bài học một khối.",
    "Đơn vị đọc là page 8 KB. Logical reads đếm số lần đọc page trong buffer pool (một page có thể bị đọc nhiều lần); physical reads chỉ khi page chưa có trong RAM.",
    "CPU time, elapsed time, estimated cost và estimated/actual rows trả lời những câu hỏi khác nhau — đọc đúng từng số trước khi kết luận query nhanh hay chậm."])
p0 += h2("cau-hoi-mo-dau", "Vấn đề mở đầu: chênh lệch chi phí đọc giữa hai truy vấn")
p0 += ('<p>Hai câu dưới chạy trên cùng bảng chi tiết đối soát 620.004 dòng, cùng trả về một con số. Câu thứ nhất lọc theo khoá chính, câu thứ hai lọc theo ngày giao dịch.</p>')
p0 += code(fmt_sql(SQL["02a"])) + code(fmt_sql(SQL["02b"]))
p0 += predict("Mỗi câu đọc bao nhiêu page 8 KB? Câu nào nhanh hơn, và nhanh hơn bao nhiêu lần?",
              f'<p><b>{N("02a")} page</b> và <b>{N("02b")} page</b> — gấp {vn(reads("02b") / reads("02a"))} lần. Hai câu khác nhau về điều kiện và mục đích, '
              'nên đây không phải phép so “seek tốt, scan xấu”; nó là câu hỏi mà cả bài sẽ trả lời:</p><ul>'
              '<li>SQL Server lưu dữ liệu ở đâu, đọc theo đơn vị nào? — mục dưới và <a href="lesson-query-tuning-1-index.html#page-8kb">Phần 1</a></li>'
              '<li>Index giúp tìm đúng page thế nào? — <a href="lesson-query-tuning-1-index.html#b-tree">Phần 1 › B-tree</a></li>'
              '<li>Vì sao có index mà SQL Server vẫn không dùng? — <a href="lesson-query-tuning-1-index.html#tipping-point">tipping point</a>, <a href="lesson-query-tuning-2-plan.html#sargability">SARGability</a></li>'
              '<li>Ai quyết định cách đọc, dựa vào đâu? — <a href="lesson-query-tuning-2-plan.html#optimizer-cardinality">Phần 2</a>, <a href="lesson-query-tuning-3-stats.html#statistics">Phần 3</a></li></ul>'
              + metrics("02a,02b") + fig("fig-seek-scan", "Seek đi theo cây (vài page), scan đọc mọi page lá — nguồn gốc của 3 và 27.029."))

p0 += h2("hanh-trinh", "Kiến trúc xử lý truy vấn: từ parse tới storage engine")
p0 += ('<p>Service Spring Boot gửi câu SQL và tham số qua JDBC. Bên trong SQL Server, câu đó đi qua các khối dưới đây. Bài học từng khối một, nên hình này là bản đồ để biết mình đang ở đâu.</p>')
p0 += fig("fig-journey", "Mô hình đơn giản hoá: Phần 1 học storage engine và index, Phần 2 học optimizer và plan, Phần 3 học statistics và plan cache — đầu vào của optimizer.")
p0 += ('<ol><li><b>Parse + bind</b>: kiểm cú pháp, tìm bảng, cột, kiểu dữ liệu. Lỗi “Invalid column name” sinh ra ở đây.</li>'
       '<li><b>Query optimizer</b>: <i>chưa chạy gì cả</i>. Nó ước mỗi bước sẽ có bao nhiêu dòng (dựa vào <b>statistics</b>), tính cost cho các cách làm, chọn cách rẻ nhất — đó là <b>execution plan</b>. '
       'Plan được lưu vào <b>plan cache</b> để lần sau khỏi compile lại.</li>'
       '<li><b>Execution engine</b>: chạy plan, mỗi toán tử (Index Seek, Nested Loops, Sort…) kéo dòng từ toán tử con.</li>'
       '<li><b>Storage engine</b>: thực hiện seek, scan, lookup trên B-tree của index; mọi lần đọc đi qua <b>buffer pool</b>.</li></ol>')
p0 += ('<p>Hai giai đoạn này tách biệt là chìa khoá của cả bài: <b>quyết định cách chạy</b> (dựa vào ước tính) và <b>chạy thật</b> (trên dữ liệu thật). '
       'Vì vậy index đúng mà plan vẫn tệ được, cost ước tính thấp mà chạy vẫn lâu được, và cùng một câu có thể nhanh với tham số này, chậm với tham số khác.</p>')
p0 += quiz([("Optimizer có chạy thử query để biết số dòng không?", "Không. Nó ước từ statistics; chạy thật là việc của execution engine, sau khi plan đã chọn xong."),
            ("Lần chạy thứ hai của cùng một câu có qua optimizer không?", "Thường là không: plan lấy từ plan cache (trừ khi plan bị đẩy ra, stats đổi, hoặc có RECOMPILE).")])

p0 += h2("buffer-pool", "Bộ nhớ đệm dữ liệu: page, buffer pool và data file")
_a03 = _ct("03a")
p0 += (f'<p>Dữ liệu nằm trong data file trên đĩa, chia thành <b>page</b> 8 KB. Muốn đọc một dòng, SQL Server phải có page chứa nó trong <b>buffer pool</b> (vùng RAM). '
       f'Mỗi lần một toán tử cần một page, đó là một <b>logical read</b>. Nếu page chưa có trong RAM thì phải đọc từ đĩa trước — <b>physical read</b>. '
       f'Khi scan, SQL Server đoán trước các page sắp cần và nạp sẵn theo khối — <b>read-ahead</b>.</p>')
p0 += fig("fig-extent", "Page 8 KB là đơn vị đọc; 8 page liền nhau là một extent — khối mà read-ahead thường nạp một lần.")
p0 += ('<ul>'
       f'<li>Lần đầu chạy 03a (tìm một mã giao dịch) trên cache lạnh: {_a03["logical_reads"]} logical reads, trong đó {_a03["physical_reads"]} page phải đọc từ đĩa.</li>'
       f'<li>Scan cả bảng ở 05a: {N("05a")} logical reads, {vn(_ct("05a")["read_ahead"])} page được nạp trước bằng read-ahead.</li>'
       f'<li>Logical reads là số <b>lượt</b> đọc page, không phải số page khác nhau. 05a2 ép 580.201 Key Lookup: <b>{N("05a2")}</b> logical reads, '
       f'trong khi cả bảng chỉ có {N("05a")} page — mỗi lookup đi lại 3 page của cây, cùng một page bị đọc nhiều lần.</li></ul>')
p0 += callout("warn", "Hiểu lầm thường gặp", "<p>“Logical reads không tốn gì vì đọc từ RAM.” — Mỗi lượt vẫn tốn CPU (khoá page, tìm trong page). 1,7 triệu lượt đọc RAM của 05a2 tốn "
              f"CPU {T('05a2', 'cpu_ms')} ms, so với {T('05a', 'cpu_ms')} ms của scan.</p>")
p0 += quiz([("Chạy cùng một câu hai lần liền, physical reads lần hai thường bằng bao nhiêu? Logical reads thì sao?", "Physical thường về 0 vì page đã nằm trong buffer pool; logical reads giữ nguyên vì plan vẫn đọc đúng chừng ấy page."),
            ("Vì sao logical reads có thể lớn hơn số page của bảng?", "Vì nó đếm lượt đọc: Key Lookup hay Nested Loops đọc lại cùng một page nhiều lần.")])

p0 += h2("khong-cache-ket-qua", "Cơ chế cache: page và plan, không có result cache")
_txt = lambda lab, key: next(int(x.split("=")[1]) for x in RES[lab]["text"] if x.startswith(key + "="))
_q15 = dict(kv.split("=") for kv in RES["15q"]["text"][0].split())
_r1, _r2 = _ct("15r1"), _ct("15r2")
p0 += ('<p>Lần chạy thứ hai của một câu thường nhanh hơn hẳn, nên nhiều người kết luận SQL Server “nhớ kết quả”. Không phải vậy. '
       'SQL Server có hai cache liên quan tới một câu SELECT: <b>buffer pool</b> giữ <i>page</i> dữ liệu và index, <b>plan cache</b> giữ <i>execution plan</i>. '
       'Nó <b>không có cache kết quả</b>: lần chạy nào cũng chạy lại plan, đọc lại page, đếm lại từng dòng. '
       '(Một số hệ khác có: MySQL ≤ 5.7 có query cache, Azure Synapse có result set caching. SQL Server thì không; muốn dùng lại kết quả phải tự làm — indexed view, bảng tổng hợp, cache ở ứng dụng.)</p>')
p0 += predict("Chạy cùng một câu đếm trên bảng chi tiết 5 lần liền. Lần đầu đọc 25.770 page. Lần thứ 5 đọc bao nhiêu page, và bao nhiêu page phải lấy từ đĩa?",
              f'<p>Vẫn <b>{N("15r5")}</b> logical reads; <b>0</b> page từ đĩa. Elapsed giảm từ {T("15r1")} ms xuống {T("15r5")} ms chỉ vì page đã nằm trong RAM.</p>')
p0 += ('<div class="demo"><p class="step">Mục tiêu</p><p>Chứng minh bằng số đo rằng thứ được cache là page và plan, không phải kết quả. '
       'Demo 15 đưa riêng DB lab về cache lạnh bằng <code>ALTER DATABASE TUNING_LAB SET OFFLINE / ONLINE</code> '
       '(không dùng <code>DBCC DROPCLEANBUFFERS</code> vì lệnh đó xoá cache của cả server dùng chung), rồi chạy cùng một câu 5 lần qua <code>sp_executesql</code>.</p>'
       '<p class="step">Câu lệnh (cùng văn bản, cùng tham số, 5 lần)</p>'
       + code("SELECT COUNT(*)\nFROM recon.TRANSACTION_COMPARE_DETAIL\nWHERE ORG_TRANS_AMOUNT >= 100000\nOPTION (MAXDOP 1);")
       + fig("fig-no-result-cache", "Kết quả demo 15: page vào buffer pool sau lần 1, plan được dùng lại, nhưng lần nào cũng đọc đủ 25.770 page để đếm lại.")
       + metrics("15r1,15r2,15r3,15r4,15r5,15u,15v,15w,15x,15k1,15k2,15k3")
       + '<p class="step">Bằng chứng</p><ul>'
       f'<li><b>Bằng chứng quyết định — lần 2 đến 5, dữ liệu không đổi, plan vẫn chạy lại từ đầu</b>: mỗi lần {vn(_r1["logical_reads"])} logical reads, '
       f'và actual plan của lần 5 cho thấy Clustered Index Scan đọc {vn(RT("15r5", "Clustered Index Scan", "ActualRowsRead"))} dòng để trả {vn(RT("15r5", "Clustered Index Scan", "ActualRows"))} dòng — y như lần 1. '
       f'Lần 1 có {vn(_r1["physical_reads"] + _r1["read_ahead"])} page đọc từ đĩa ({vn(_r1["read_ahead"])} là read-ahead), từ lần 2 là 0. '
       'Giữa các lần không có gì thay đổi, nên một cache kết quả bất kỳ — kể cả loại tự huỷ khi dữ liệu đổi — đều phải trả lần 2 mà không đọc page nào. Điều đó không xảy ra.</li>'
       f'<li><b>Phản biện “lần 1 đã cache kết quả nên lần 2 mới nhanh”</b>: demo đưa page ra khỏi RAM lần nữa, rồi làm nóng bằng một câu <i>khác</i> '
       f'(<code>MAX(DETAIL_ID) … WHERE ORG_TRANS_AMOUNT &lt; 0</code>, 15w: {T("15w")} ms, {vn(_ct("15w")["physical_reads"] + _ct("15w")["read_ahead"])} page từ đĩa). '
       f'Sau đó câu đích chạy <b>lần đầu tiên</b> (văn bản mới, chưa từng chạy, chưa có plan — không thể có kết quả nào của nó trong cache): '
       f'15x mất <b>{T("15x")} ms, 0 page từ đĩa</b>, nhanh y như “lần 2” ({T("15r2")} ms). Ba ngưỡng chưa từng dùng, ba kết quả chưa từng có '
       f'({vn(_txt("15k1", "result"))}, {vn(_txt("15k2", "result"))}, {vn(_txt("15k3", "result"))}) cũng chỉ {T("15k3")}–{T("15k2")} ms. '
       'Vậy tốc độ “lần 2” đến từ page đã nằm trong RAM — câu nào đọc các page đó cũng được hưởng — chứ không đến từ kết quả của lần 1.</li>'
       f'<li><b>Thứ nằm trong RAM là page và plan</b>: <code>sys.dm_os_buffer_descriptors</code> đếm page của bảng trong buffer pool — {_txt("15p", "buffer_pages")} trước khi chạy, '
       f'{vn(_txt("15r1", "buffer_pages"))} sau lần 1 — gần như toàn bộ clustered index ({vn(int(PK0[3]))} page lá cộng các page tầng trên). '
       f'<code>sys.dm_exec_query_stats</code> cho thấy <b>{_q15["plans"]} plan</b> dùng <b>{_q15["executions"]} lần</b>, tổng {vn(int(_q15["total_logical_reads"]))} logical reads = 5 × {vn(int(_q15["min_logical_reads"]))}, '
       f'tổng CPU {_q15["total_worker_time_ms"]} ms: plan được dùng lại, công việc thì không.</li>'
       f'<li><b>Phép thử phụ — đổi dữ liệu</b>: UPDATE 1.000 dòng trong transaction rồi chạy lại, kết quả từ {vn(_txt("15r5", "result"))} thành {vn(_txt("15u", "result"))}; '
       f'ROLLBACK xong về {vn(_txt("15v", "result"))}. Phép thử này <i>một mình</i> không chứng minh được gì: một cache kết quả biết tự huỷ khi bảng đổi cũng cho đúng kết quả như vậy. '
       'Nó chỉ xác nhận kết quả luôn mới; bằng chứng không có cache kết quả là ý thứ nhất.</li></ul>'
       '<p class="step">Bài học</p><p>“Lần 2 nhanh” là nhờ buffer pool (bớt đọc đĩa) và plan cache (bớt compile), không bớt việc đọc page và tính toán. '
       'Vì vậy khi tuning, so <b>logical reads</b> chứ không so elapsed giữa lần chạy lạnh và lần chạy nóng; và một câu đọc 25.770 page thì lần nào cũng tốn 25.770 lượt đọc, dù đã chạy trăm lần.</p></div>')
p0 += '<div class="source"><b>Tài liệu chính thống</b> (Microsoft Learn): <a href="https://learn.microsoft.com/en-us/sql/relational-databases/memory-management-architecture-guide" target="_blank" rel="noopener">Memory management architecture guide</a> — SQL Server dựng buffer pool trong bộ nhớ để giữ các page đọc từ database, mỗi buffer là một page 8 KB; <a href="https://learn.microsoft.com/en-us/sql/relational-databases/query-processing-architecture-guide#execution-plan-caching-and-reuse" target="_blank" rel="noopener">Execution plan caching and reuse</a> — vùng nhớ lưu execution plan gọi là plan cache, plan được dùng lại để khỏi compile. Microsoft không có câu nào viết thẳng “SQL Server không cache kết quả”; cache kết quả chỉ được mô tả như một tính năng riêng của kho dữ liệu: <a href="https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/performance-tuning-result-set-caching" target="_blank" rel="noopener">Result set caching</a> của Azure Synapse dedicated SQL pool (bật bằng <code>RESULT_SET_CACHING</code>), và tuỳ chọn này không có trong cú pháp <a href="https://learn.microsoft.com/en-us/sql/t-sql/statements/alter-database-transact-sql-set-options" target="_blank" rel="noopener">ALTER DATABASE SET</a> của SQL Server. Vì vậy bài dùng số đo của demo 15 làm bằng chứng chính, còn tài liệu xác nhận cơ chế.</div>'
p0 += callout("warn", "Hiểu lầm thường gặp", "<p>“Câu này chạy lần đầu chậm, lần sau nhanh, nên không cần tối ưu.” — Lần sau chỉ hết phần đọc đĩa. "
              f"Mỗi lần vẫn {N('15r2')} logical reads và ~{T('15r2', 'cpu_ms')} ms CPU; 100 request đồng thời là 100 lần như vậy. "
              "Khi buffer pool bị đẩy ra (RAM thiếu, bảng khác chiếm chỗ), lần chạy “nóng” lại thành lần chạy lạnh.</p>")
p0 += quiz([("Chạy lại cùng một câu, thứ gì SQL Server dùng lại được?", "Plan (plan cache) và page đã nằm trong buffer pool. Kết quả thì không: plan chạy lại từ đầu."),
            ("Vì sao demo 15 không dùng DBCC DROPCLEANBUFFERS để làm lạnh cache?", "Lệnh đó xoá page sạch của mọi DB trên server; server lab dùng chung nên chỉ đưa riêng TUNING_LAB OFFLINE/ONLINE.")])

p0 += h2("chi-so-do", "Các chỉ số đo hiệu năng và cách diễn giải")
p0 += ('<p>Cả bài dùng <code>SET STATISTICS IO, TIME ON</code> và actual execution plan. Mỗi con số trả lời một câu hỏi khác nhau:</p>')
_b = RES["02b"]
p0 += table(["Con số", "Nghĩa", "Ví dụ trong lab"], [
    ["Logical reads", "số lượt đọc page qua buffer pool", f"02a: {N('02a')}; 02b: {N('02b')}"],
    ["Physical reads", "số page phải đọc từ đĩa vì chưa có trong RAM", f"03a cache lạnh: {_a03['physical_reads']}"],
    ["Read-ahead reads", "số page được nạp trước để phục vụ scan", f"05a: {vn(_ct('05a')['read_ahead'])}"],
    ["CPU time", "tổng thời gian CPU của mọi thread", f"02b: {T('02b', 'cpu_ms')} ms trên {_b['plans'][0]['dop']} thread"],
    ["Elapsed time", "thời gian thật từ lúc bắt đầu tới lúc xong", f"02b: {T('02b')} ms — nhỏ hơn CPU vì chạy song song; 02c: CPU {T('02c', 'cpu_ms')} ms, elapsed {T('02c')} ms — phần còn lại là chờ"],
    ["Estimated cost", "chi phí optimizer <i>ước</i>, đơn vị trừu tượng, không phải giây", f"02a: {vn(RES['02a']['plans'][0]['est_cost'], 4)}; 02b: {vn(_b['plans'][0]['est_cost'], 1)}"],
    ["Estimated / actual rows", "optimizer đoán bao nhiêu dòng / thật sự bao nhiêu", "13m: ước 5.794 / thực 500.000 (Phần 3)"],
    ["Actual rows read", "số dòng phải đọc để ra số dòng trả về", f"13n: đọc {vn(RT('13n', 'Clustered Index Scan', 'ActualRowsRead'))}, trả {vn(RT('13n', 'Clustered Index Scan', 'ActualRows'))}"]])
p0 += ('<p>Quy ước của bài: so <b>logical reads</b> trước — ổn định giữa các lần chạy. CPU và elapsed dao động theo tải của máy dùng chung, nên chỉ dùng khi chênh lệch lớn, '
       'hoặc khi reads giống nhau mà thời gian khác nhau (UDF ở Phần 3). Elapsed cao mà CPU và reads thấp thì query đang <b>chờ</b> (lock, I/O, bộ nhớ) — không phải chuyện index.</p>')
p0 += quiz([("CPU time lớn hơn elapsed time có vô lý không?", f"Không: parallel plan cộng CPU của mọi thread. 02b: CPU {T('02b', 'cpu_ms')} ms, elapsed {T('02b')} ms trên {_b['plans'][0]['dop']} thread."),
            ("Cost 0,5 có nghĩa là query chạy nửa giây không?", "Không. Cost là đơn vị của cost model, chỉ dùng để so các plan với nhau.")])
p0 += '<p class="next">Tiếp theo: <a href="lesson-query-tuning-1-index.html">Phần 1. Cấu trúc lưu trữ và index →</a></p>'
page("lesson-query-tuning-0-nen.html", "0", "Cách thực thi query trong SQL Server và các chỉ số đo hiệu năng",
     "Trước khi vào page và index: một câu SQL đi qua những khối nào trong SQL Server, dữ liệu được đọc theo đơn vị nào, và logical reads, CPU, elapsed, cost, estimated rows nói lên điều gì.",
     p0)

# =============================================================== PHẦN 1
p1 = summary([
    "Mọi dữ liệu nằm trong page 8 KB; slot array 2 byte ở cuối page giữ thứ tự key nên chèn/xoá không phải dời dòng.",
    f"Index là B-tree dựng từ page: bảng chi tiết đối soát 620.004 dòng chỉ sâu 3 tầng, nên tìm một giá trị theo key (point seek) đọc {N('01e')} page — mỗi tầng một page.",
    f"Non-clustered index cần Key Lookup cho cột thiếu; khi số dòng vượt ~{vn(TIP_SEEK)}–{vn(TIP_SCAN)} (≈1 % bảng này — kết quả riêng của lab, không phải ngưỡng chung) optimizer đổi sang scan. INCLUDE, thứ tự cột composite và việc bỏ <code>SELECT *</code> là ba cách giữ query trong index."])
p1 += predict(f'Bảng chi tiết đối soát có 620.004 dòng, nằm trên {vn(int(PK0[3]))} page lá. Tìm đúng một <code>DETAIL_ID</code> thì SQL Server đọc bao nhiêu page: '
               f'gần {vn(int(PK0[3]))}, khoảng {vn(int(PK0[3]) // 2)}, hay chỉ vài page?',
               f'<p><b>{N("01e")} page</b> (demo 01e). Phần này giải thích vì sao: page 8 KB → slot array → B-tree 3 tầng → các loại index.</p>')
p1 += ('<p>Cả bài dùng <b>hai bảng chính</b> của hệ thống đối soát (bản sao trong <code>TUNING_LAB.recon</code>): '
       '<code>TRANSACTION_COMPARE_DETAIL</code> — <b>bảng chi tiết đối soát</b>, 620.004 dòng, mỗi dòng là một giao dịch đã so khớp với '
       '<code>COMPARE_ID</code> (lần đối soát), <code>RECONCILIATION_STATUS</code> (00 khớp, 01/02 lệch một phía, 03 khớp một phần), '
       '<code>ORG_FT</code> (mã giao dịch), <code>ORG_TRANS_DATE</code>, <code>ORG_TRANS_AMOUNT</code>, <code>TAG</code>; và hai phía nguồn '
       '<code>TRANSACTION_VPB_DETAIL</code> / <code>TRANSACTION_MERCHANT_DETAIL</code> (616.603 dòng mỗi bảng). Index là đúng bộ index của DB thật '
       '(lấy từ <code>sys.indexes</code>); index nào bài lab tự thêm đều mang tiền tố <code>lab_</code>.</p>')

# ---- Page 8 KB
p1 += h2("page-8kb", "Cấu trúc data page 8 KB", "0:05:31,0:07:23")
p1 += ('<p>SQL Server không đọc “một dòng”. Đơn vị nhỏ nhất nó đọc từ đĩa vào bộ nhớ, key, ghi log và đếm trong <code>STATISTICS IO</code> là '
       '<b>page</b> (data page) 8.192 byte. Muốn hiểu vì sao một query đọc 3 hay 25.770 page, trước hết phải thấy bên trong một page có gì.</p>')
p1 += fig("fig-page", "Bản đồ byte của một page (ví dụ minh hoạ): header 96 byte; dòng ghi xuôi theo thứ tự chèn 30 → 52 → 45; slot array mọc ngược từ byte 8192 giữ thứ tự key 30 → 45 → 52.")
p1 += ('<ul><li><b>Byte 0–95: page header</b> — số page (<code>m_pageId</code>), page trước/sau cùng tầng (<code>m_prevPage</code>, <code>m_nextPage</code>), số slot, số byte trống…</li>'
       '<li><b>Từ byte 96: dòng dữ liệu</b>, ghi <b>xuôi theo thứ tự chèn</b>. Dòng 30 (84 byte) ở byte 96, dòng 52 ở byte 180; chèn 45 sau thì 45 nằm ở byte 260 — sau 52.</li>'
       '<li><b>Cuối page: slot array</b>, mỗi slot 2 byte chứa offset của một dòng, mọc <b>ngược</b> từ byte 8192. Slot chỉ chứa offset, không chứa key; nhưng slot được <b>xếp theo thứ tự key</b> của dòng nó trỏ tới: Slot[0]=96 (dòng ở byte 96 có key 30), Slot[1]=260 (key 45), Slot[2]=180 (key 52).</li>'
       '<li><b>Ở giữa: vùng trống</b>; dòng mọc từ trái, slot mọc từ phải. Khi dòng mới phải nằm ở page này (theo thứ tự key của index) mà không còn đủ chỗ, kể cả sau khi dồn các lỗ trống, SQL Server tách page (<b>page split</b>); chèn vào cuối index thì thường chỉ cấp page mới.</li>'
       '<li><b>Prev/Next</b> nối các page cùng tầng thành danh sách liên kết đôi — đó là thứ cho phép đọc một key range (range scan) đi dọc từ page này sang page kế.</li></ul>')
p1 += h3("vi-sao-slot-array", "Vì sao cần slot array 2 byte", extra=True)
p1 += ('<p><b>1. Tìm nhị phân dù dòng dài ngắn khác nhau.</b> Cột <code>VARCHAR</code>/<code>NVARCHAR</code> làm dòng dài không đều (trong bảng chi tiết: 314 hay 318 byte tuỳ độ dài TAG), '
       'nên không tính được “dòng thứ k bắt đầu ở byte nào” từ đầu page. Slot thì luôn 2 byte: offset của dòng thứ k nằm ở byte <code>8192 − 2·(k+1)</code>. '
       'Đọc 2 byte đó (ví dụ ra 366) rồi nhảy thẳng tới byte 366 — không phải đi qua các dòng đứng trước. '
       '<b>Slot chỉ chứa vị trí, không chứa key</b>: key nằm trong chính dòng dữ liệu. Vì slot array xếp theo thứ tự key, tìm nhị phân vẫn làm được, '
       'nhưng mỗi lần so là ba bước: (1) đọc 2 byte của slot giữa → offset; (2) nhảy tới offset đó; (3) đọc key trong dòng rồi so. '
       'Với 25 slot của một page lá thật, tối đa 5 lần như vậy. Tất cả diễn ra trong cùng một page 8 KB đã nằm trong bộ nhớ, nên không tốn thêm logical read nào.</p>')
p1 += fig("fig-slot-search", "Ý 1: slot cố định 2 byte → nhảy thẳng tới dòng thứ k; key đọc từ dòng, nên mỗi bước tìm nhị phân là slot → offset → dòng → key.")
p1 += ('<p><b>2. Đổi thứ tự logic mà không dời dữ liệu.</b> Có 30 (byte 96) và 52 (byte 180), chèn 45: ghi 45 vào chỗ trống kế tiếp (byte 260), '
       'rồi chỉ chèn số 260 vào giữa slot của 30 và 52 (dời vài slot phía sau, mỗi slot 2 byte). Đọc theo slot vẫn là 30 → 45 → 52; không byte dữ liệu nào bị copy.</p>')
p1 += fig("fig-slot-insert", "Ý 2: chèn 45 vào giữa — dữ liệu ghi xuôi, chỉ slot array đổi.")
p1 += (f'<p><b>3. Xoá và dọn chỗ (compaction) — bổ sung, đính chính.</b> Nhiều tài liệu nhập môn nói “xoá = gán offset của slot về 0”. Với <b>index</b> (clustered/non-clustered) điều đó chưa đúng. '
       f'Đo trên một page thật của bản sao (demo 01g): <code>DELETE</code> 3 dòng chỉ <b>đánh dấu ghost record</b> (cờ trong header của dòng): <code>m_slotCnt</code> vẫn {G["01g1"][5]}, '
       f'<code>m_ghostRecCnt</code> = {G["01g1"][6]}, <code>m_freeCnt</code> chưa đổi ({G["01g1"][7]} byte) — nên <code>ROLLBACK</code> lấy lại được. Sau khi commit, tiến trình nền <b>ghost cleanup</b> '
       f'(~{GWAIT} s) mới xoá thật: <code>m_slotCnt</code> {G["01g4"][5]}, <code>m_freeCnt</code> {G["01g4"][7]} byte, nhưng <code>m_freeData</code> vẫn {G["01g4"][8]}: dòng <b>không</b> dời, chỗ trống là các lỗ rời rạc. '
       f'Chèn một dòng 524 byte trong khi chỗ trống liền ở cuối chỉ ~174 byte: SQL Server <b>compact</b> page — dồn các dòng còn sống, viết lại offset trong slot — rồi mới ghi '
       f'(<code>m_freeData</code> {G["01g4"][8]} → {G["01g5"][8]}). Chỉ <b>heap</b> mới để lại slot rỗng (offset 0): xoá slot 3 trên bản sao heap thì <code>m_slotCnt</code> vẫn {G["01h1"][5]}, '
       f'<code>m_ghostRecCnt</code> {G["01h1"][6]}, <code>m_freeCnt</code> {G["01h0"][7]} → {G["01h1"][7]}.</p>')
p1 += fig("fig-slot-delete", "Ý 3 (đo thật, demo 01g/01h): ghost record → ghost cleanup → compaction; heap để lại slot rỗng.")
p1 += ('<p><b>Compaction có làm non-clustered index trỏ sai không?</b> Không, vì không index nào lưu <i>offset byte</i> của dòng. '
       'Slot array chính là lớp gián tiếp cho phép dời dòng: thứ bên ngoài trỏ tới (nếu có) là <b>số thứ tự slot</b>, còn offset nằm bên trong slot thì đổi thoải mái.</p>')
p1 += table(["", "Non-clustered index lưu gì để quay về dòng", "Compaction (dời dòng trong page)", "Dòng phải sang page khác"], [
    ["Bảng có clustered index (như bảng đối soát)", "giá trị <b>clustered key</b> (DETAIL_ID), không lưu vị trí",
     "không ảnh hưởng: Key Lookup tìm theo key từ gốc cây", "không ảnh hưởng, kể cả page split; cái giá là mỗi Key Lookup đi lại ~3 page (04e)"],
    ["Heap", "<b>RID</b> = (file:page:<b>số slot</b>) — số thứ tự slot, không phải offset",
     "không ảnh hưởng: số slot giữ nguyên, chỉ offset trong slot đổi", "để lại <b>forwarding stub</b> ở RID cũ trỏ sang chỗ mới; RID vẫn đúng nhưng tốn thêm một lượt đọc (forwarded fetch)"]])
p1 += ('<p>Hệ quả: trên page của <b>index</b>, số slot được phép đổi (chèn 45 vào giữa thì dòng 52 từ Slot[1] thành Slot[2]) vì không ai giữ số slot đó. '
       'Trên <b>heap</b> thì không: xoá dòng chỉ để slot rỗng (offset 0) chứ không đánh lại số, vì RID của các non-clustered index đang giữ số slot. '
       'Nguồn: <a href="https://learn.microsoft.com/en-us/sql/relational-databases/sql-server-index-design-guide?view=sql-server-ver16" target="_blank" rel="noopener">Index architecture and design guide</a> '
       '(row locator là clustered key hoặc RID gồm file, page, số dòng trong page); '
       '<a href="https://learn.microsoft.com/en-us/sql/relational-databases/indexes/heaps-tables-without-clustered-indexes?view=sql-server-ver16" target="_blank" rel="noopener">Heaps</a> (forwarding pointer khi dòng phải dời).</p>')
p1 += code("""-- demo 01g (rút gọn): đọc header + slot array bằng DBCC PAGE ... WITH TABLERESULTS, trên bản sao lab.page_demo
BEGIN TRAN;
DELETE lab.page_demo WHERE DETAIL_ID IN (@k1, @k2, @k3);   -- slot 5, 10, 15 của page
EXEC lab.page_state @f, @p, 'g1_deleted_open_tran', N'lab.page_demo';   -- m_ghostRecCnt = 3
ROLLBACK;""")
p1 += h3("page-that", "Trên dữ liệu thật: một page lá của bảng chi tiết đối soát", extra=True)
p1 += (f'<p>Page lá chứa <code>DETAIL_ID = 1000</code> của <code>PK_TRANSACTION_COMPARE_DETAIL</code> (tìm bằng <code>sys.fn_PhysLocCracker(%%physloc%%)</code>, đọc bằng '
       f'<code>DBCC PAGE(…, 1) WITH TABLERESULTS</code>): <code>m_pageId</code> {REALH[1]}, <code>m_prevPage</code> {REALH[2]}, <code>m_nextPage</code> {REALH[3]}, '
       f'<code>m_slotCnt</code> {REALH[5]}, <code>m_freeCnt</code> {REALH[7]} byte. 25 dòng (DETAIL_ID 992–1016) xếp liền từ byte 96, Slot[0] = 96, Slot[1] = 410, Slot[2] = 724… '
       f'Chỉ key và kích thước được in; giá trị cột nghiệp vụ không ra khỏi DB.</p>')
p1 += fig("fig-page-real", "Page lá thật: 25 dòng ~315 byte, 172 byte trống, slot array 50 byte (demo 01p).")
p1 += callout("warn", "Hiểu lầm thường gặp", "<p>“Page đầy là hỏng” — không. Page lá của index vừa dựng đầy ~97 % là tốt cho đọc (ít page). Cái giá có thể đến khi phải chèn vào giữa một page không còn đủ chỗ: page split, tách đôi và để lại hai page nửa rỗng.</p>")
p1 += quiz([("Vì sao không lưu dòng theo đúng thứ tự key trong vùng dữ liệu luôn cho đơn giản?",
             "Vì mỗi lần chèn vào giữa sẽ phải dời mọi byte phía sau. Slot array tách thứ tự logic (key) khỏi vị trí vật lý: chèn chỉ tốn 2 byte slot."),
            ("Sau DELETE đã commit, m_freeCnt có tăng ngay không?",
             f"Không ngay. Dòng thành ghost; demo 01g3 ngay sau commit vẫn m_ghostRecCnt {G['01g3'][6]}. Ghost cleanup chạy nền mới trả chỗ (~{GWAIT} s)."),
            ("Vì sao heap không “dồn số slot” sau khi xoá?",
             "Index non-clustered trên heap trỏ tới dòng bằng RID = (file:page:số slot). Đánh lại số slot sẽ làm mọi RID trỏ sai."),
            ("Compaction dời dòng sang byte khác — vì sao RID và Key Lookup vẫn đúng?",
             "RID giữ số slot chứ không giữ offset; compaction chỉ sửa offset bên trong slot. Bảng có clustered index thì non-clustered lưu clustered key, nên tìm lại theo key, không phụ thuộc vị trí.")])

# ---- Extent & IAM
p1 += h2("extent-iam", "Cấp phát không gian: extent và IAM", extra=True)
p1 += (f'<p>Page được cấp theo <b>extent</b> = 8 page liền nhau = 64 KB. Mỗi index có các trang <b>IAM</b> (Index Allocation Map) — một bitmap cho biết extent nào thuộc index đó. '
       f'Leaf level của <code>PK_TRANSACTION_COMPARE_DETAIL</code> có {vn(int(PK0[3]))} page ≈ {vn(int(PK0[3]) / 8)} extent. Đây là lý do scan có thể read-ahead từng khối 64 KB, '
       'còn seek vẫn đi từng page theo cây. Phần này chỉ cần nhớ ngắn: page là đơn vị đọc, extent là đơn vị cấp phát.</p>')
p1 += fig("fig-extent", "Extent = 8 page; IAM ghi extent nào thuộc index nào.")
p1 += quiz([("Một index 25.713 page chiếm khoảng bao nhiêu MB?", "25.713 × 8 KB ≈ 201 MB (≈ 3.214 extent)."),
            ("IAM có giúp seek nhanh hơn không?", "Không. IAM dùng khi cấp phát và khi scan theo thứ tự cấp phát; seek đi theo pointer trong index page của B-tree.")])

# ---- B-tree
p1 += h2("b-tree", "Cấu trúc B+ tree của index", "0:07:23,0:10:12,0:12:56")
p1 += (f'<p>Index là các page sắp thành <b>B-tree</b> (cây cân bằng; SQL Server dùng biến thể B+ tree). <b>Leaf level</b> (leaf) là chuỗi page nối Prev/Next theo thứ tự key. '
       f'<b>Tầng trên</b> (trung gian, gốc) là index page: mỗi mục = key đầu tiên của một page con + số page con. Cây của primary key bảng chi tiết đối soát đo bằng '
       f'<code>sys.dm_db_index_physical_stats</code>: 1 page gốc (root, {ROOTP[3]} mục), {PK1[3]} page trung gian, {vn(int(PK0[3]))} page lá — <code>index_depth</code> = 3.</p>')
p1 += fig("fig-btree", "B-tree thật của PK_TRANSACTION_COMPARE_DETAIL (demo 01b–01e): tìm DETAIL_ID 1000 đi root → tầng 1 → page lá = 3 page.")
p1 += fig("fig-btree-capacity", "Vì sao cây nông: một mục tầng trên chỉ ~15 byte nên mỗi index page trỏ được hàng trăm page con.")
_c02 = next(o for o in RES["02c"]["plans"][0]["ops"] if o["physical"] == "Clustered Index Seek")
p1 += sim("btree", "đường đi trên B+ tree",
          "Kéo thanh trượt: tìm một giá trị và tìm một khoảng đều hiện tên “Index Seek” trong plan, nhưng số page đọc khác hẳn nhau.",
          {"rows": 620004, "leaf": int(PK0[3]), "point": reads("02a"), "rangeRows": _c02["actual_rows"], "rangeReads": reads("02c")})
p1 += demo("Thấy số page phải đọc khi tìm một key bằng đúng độ sâu của cây.",
           [("01e", f'Root có {ROOTP[3]} mục → tìm nhị phân → page trung gian → page lá {REALH[1]} → slot 8. Mỗi tầng một page: {N("01e")} logical reads.')],
           "Chi phí của point seek tăng theo độ sâu cây (log của số dòng), không theo số dòng; range seek cộng thêm số page lá của khoảng. Bảng NAPAS 2.963.123 dòng cũng chỉ 3 tầng.")
p1 += quiz([("Thêm 10 triệu dòng vào bảng chi tiết thì seek theo DETAIL_ID đọc bao nhiêu page?",
             "Có thể vẫn 3, tối đa 4: 3 tầng phủ được ~5 triệu dòng với fan-out ~476; vượt quá mới thêm tầng."),
            ("Tầng trên của cây chứa gì, có chứa ORG_TRANS_AMOUNT không?",
             "Chỉ key (DETAIL_ID) và số page con. Cột dữ liệu chỉ nằm ở leaf level của clustered index.")])

# ---- Clustered, seek, scan
p1 += h2("clustered-seek-scan", "Clustered index: seek và scan", "0:14:58,0:18:59,0:21:26,0:23:15,0:27:18")
p1 += ('<p><code>PRIMARY KEY</code> mặc định tạo <b>clustered index</b> (khi bảng chưa có clustered index và không ghi <code>NONCLUSTERED</code>): leaf level của nó <b>là</b> dòng dữ liệu đầy đủ, sắp theo key. Mỗi bảng chỉ có một clustered index vì dữ liệu chỉ xếp được theo một thứ tự. '
       'Có hai cách đọc cây: <b>seek</b> (đi từ gốc xuống đúng page lá, rồi có thể đi tiếp dọc leaf level cho một range) và <b>scan</b> (đọc lần lượt mọi page lá).</p>')
p1 += fig("fig-seek-scan", "Seek đi theo cây; scan đọc mọi page lá. Số đo trên bảng chi tiết đối soát.")
p1 += demo("So seek một key, seek một range, scan cả bảng và scan dừng sớm.",
           [("02a", f'Đi đúng một đường từ root xuống: {N("02a")} page.'),
            ("02b", f'Không có index trên ORG_TRANS_DATE → đọc mọi page lá, {N("02b")} reads; cost vượt <code>cost threshold for parallelism</code> nên optimizer <i>cân nhắc</i> parallel plan, và plan parallel ước rẻ hơn nên được chọn (16 thread). Vượt ngưỡng chỉ là một điều kiện, không tự động chạy parallel. CPU {T("02b", "cpu_ms")} ms lớn hơn elapsed {T("02b")} ms vì nhiều thread cùng chạy.'),
            ("02c", f'Range DETAIL_ID trùng thứ tự cây: seek tới 1 rồi đi dọc leaf level — vẫn là “Seek” nhưng đọc {N("02c")} page cho ~100.000 dòng.'),
            ("02d", f'TOP 50 dừng sớm: scan chỉ {N("02d")} page; optimizer chọn index hẹp nhất (IX_COMPARE_STATUS_PAGE) để scan.')],
           "“Scan” không đồng nghĩa với chậm, “Seek” không đồng nghĩa với nhanh: nhìn số page thật sự đọc.",
           pairs=[("02a", "02b")])
p1 += callout("warn", "Hiểu lầm thường gặp", "<p>“Bảng có clustered index thì dữ liệu nằm liên tục trên đĩa theo key.” — Thứ tự là thứ tự <b>logic</b> qua Prev/Next; page vật lý có thể rải rác (fragmentation). Seek/scan vẫn đúng thứ tự key.</p>")
p1 += quiz([("Một query lọc DETAIL_ID BETWEEN 1 AND 100000 hiện “Clustered Index Seek”. Có nghĩa nó rẻ không?",
             f"Không nhất thiết: 02c đọc {N('02c')} page — seek tới đầu range rồi đọc dọc leaf level."),
            ("Vì sao 02d chọn IX_COMPARE_STATUS_PAGE thay vì clustered?", "Cần DETAIL_ID và RECONCILIATION_STATUS; index đó chứa cả hai và có dòng 46 byte thay vì ~324 byte — ít page hơn cho cùng 50 dòng.")])

# ---- Non-clustered + key lookup
p1 += h2("non-clustered-key-lookup", "Non-clustered index và Key Lookup", "0:33:52,0:36:15,0:42:33,0:49:05")
p1 += ('<p><b>Non-clustered index</b> là một B-tree riêng: leaf level chứa key column của index + <b>clustered key</b> (ở đây là <code>DETAIL_ID</code>) làm pointer về bảng. '
       'Index thật <code>IX_CMP_DETAIL_ORG_FT (ORG_FT)</code> phục vụ ô tìm kiếm mã giao dịch. Cần cột không có trong index thì phải quay về clustered index bằng <b>Key Lookup</b> — '
       'một lần seek nữa cho <i>từng</i> dòng.</p>')
p1 += fig("fig-nc-lookup", "IX_CMP_DETAIL_ORG_FT chứa ORG_FT + DETAIL_ID; cột khác phải Key Lookup.")
p1 += demo("Cùng điều kiện tìm theo mã giao dịch, đổi cột cần lấy.",
           [("03a", f'Cần ORG_TRANS_AMOUNT, ORG_TRANS_DATE không có trong index → Key Lookup seek lại clustered thêm 3 page: {N("03a")} reads.'),
            ("03c", f'Chỉ cần DETAIL_ID — leaf level non-clustered luôn chứa clustered key — nên dừng ở index: {N("03c")} reads.'),
            ("03b", f'COUNT(*) không cần cột nào ngoài key: Index Seek, {N("03b")} reads.'),
            ("03d", f'Chỉ thêm một cột ngoài index là đủ kéo Key Lookup vào: {N("03d")} reads.')],
           "Mỗi dòng cần cột ngoài index = 1 lần seek clustered. Với 1 dòng không đáng kể; với hàng nghìn dòng thì chính lookup là chi phí.",
           setup="""DECLARE @ft VARCHAR(200) = (SELECT ORG_FT FROM recon.TRANSACTION_COMPARE_DETAIL WHERE DETAIL_ID = 1000);
DECLARE @a BIGINT, @b DECIMAL(18,5), @c VARCHAR(50), @d DATETIME;  -- nhận giá trị, không đưa dữ liệu ra output""",
           pairs=[("03a", "03c")])
p1 += h3("tipping-point", "Tipping point: khi nào optimizer bỏ index", extra=True)
p1 += (f'<p>Lấy range <code>ORG_FT BETWEEN @lo AND @hi</code> sao cho trả về N dòng, cần <code>ORG_TRANS_AMOUNT</code> (phải lookup). Mỗi N đo ba cách: optimizer tự chọn, ép seek + lookup, ép clustered scan. '
       f'Seek + lookup tốn ~3 page/dòng (100 dòng → {N("03t_100_seek")} reads), scan luôn {N("03t_100_scan")} reads. Optimizer giữ seek tới {vn(TIP_SEEK)} dòng và đổi sang scan từ {vn(TIP_SCAN)} dòng '
       f'(≈1,1 % của 620.004) — khớp với điểm cắt của hai đường đo (8.000 dòng: seek {N("03t_8000_seek")} vs scan {N("03t_8000_scan")}).</p>')
p1 += fig("chart-tipping", "Logical reads theo số dòng (demo 03t): đường gỉ = seek + lookup, đường xanh = scan; nền cho biết optimizer chọn gì.")
_tp = [{"n": n, "seek": reads(f"03t_{n}_seek"), "scan": reads(f"03t_{n}_scan"), "auto": TIP[n]}
       for n in sorted(TIP) if f"03t_{n}_seek" in RES and f"03t_{n}_scan" in RES]
p1 += sim("tipping", "tipping point", "Kéo số dòng cần lấy: thanh nào ngắn hơn, và optimizer chọn cách nào? Mọi con số là số đo thật của demo 03t.",
          {"rows": 620004, "points": _tp})
p1 += plan("03t_6000_auto") + plan("03t_8000_auto")
p1 += callout("warn", "Hiểu lầm thường gặp", "<p>“Có index là optimizer sẽ dùng.” — Chỉ khi ước tính số dòng nhỏ hơn tipping point. Tipping point không phải hằng số: dòng càng rộng (ít dòng/page) thì scan càng đắt và tipping point càng xa.</p>")
p1 += quiz([("Vì sao 03c không cần lookup dù chỉ có index trên ORG_FT?", "Leaf level non-clustered luôn chứa clustered key (DETAIL_ID) làm pointer, nên DETAIL_ID có sẵn."),
            ("12.000 dòng thì seek + lookup đọc bao nhiêu page so với scan?", f"{N('03t_12000_seek')} so với {N('03t_12000_scan')} — optimizer chọn scan là đúng."),
            ("Nếu bảng có dòng 40 byte thay vì 324 byte, tipping point sẽ gần hay xa hơn?", "Gần hơn (ít dòng hơn): scan rẻ đi vì ít page, còn mỗi lookup vẫn ~3 page.")])

# ---- INCLUDE / covering
p1 += h2("include-covering", "Covering index và mệnh đề INCLUDE", "0:57:15,0:58:10,1:00:21")
p1 += ('<p>Màn hình chi tiết đối soát hiện 50 dòng mỗi trang cho một lần đối soát + một trạng thái. Service đã có index đúng cho việc này: '
       '<code>IX_COMPARE_STATUS_PAGE (COMPARE_ID, RECONCILIATION_STATUS, DETAIL_ID) INCLUDE (TRANS_STATUS, REVERT_STATUS, VPB_DETAIL_ID, MERCHANT_DETAIL_ID)</code>. '
       'Key column để <b>tìm và sắp</b>; cột <b>INCLUDE</b> chỉ nằm ở leaf level để query khỏi quay về bảng — index như vậy gọi là <b>covering</b> cho query.</p>')
p1 += fig("fig-include", "IX_CMP_DETAIL_COMPARE (chỉ COMPARE_ID) vs IX_COMPARE_STATUS_PAGE (key 3 cột + INCLUDE).")
p1 += demo("Trang 1 (50 dòng) của lần đối soát 760, trạng thái 03 — với covering index, với index chỉ có COMPARE_ID, và khi thêm một cột ngoài index.",
           [("04a", f'Seek tới (760, \'03\') rồi đọc 50 key liên tiếp, đã theo DETAIL_ID nên không Sort; mọi cột có ở leaf level: {N("04a")} reads.'),
            ("04b", f'Index chỉ có COMPARE_ID không biết trạng thái: đọc từng dòng của lần 760 và lookup để xem trạng thái tới khi đủ 50 dòng \'03\' — 1.024 lookup, {N("04b")} reads.'),
            ("04c", f'Chỉ thêm ORG_TRANS_AMOUNT (ngoài INCLUDE) — index không còn covering, optimizer <b>tự chọn</b> scan clustered theo DETAIL_ID tới khi đủ 50 dòng khớp: {N("04c")} reads. Lý do là <b>row goal</b> (Phần 2): với TOP 50 nó giả định dòng khớp rải đều nên scan một đoạn ngắn là đủ; nhưng lần 760 nằm ở cuối bảng.'),
            ("04d", f'Cùng câu 04c, ép IX_COMPARE_STATUS_PAGE: seek + 50 Key Lookup (mỗi lookup ~3 page): {N("04d")} reads — rẻ hơn nhiều so với lựa chọn của optimizer.')],
           "Cột lọc bằng = trước, cột sắp sau, cột chỉ để trả về thì INCLUDE. Thêm một cột vào SELECT có thể làm hỏng covering, và khi đó optimizer có thể chọn cách còn tệ hơn Key Lookup (04c vs 04d) — vì sao nó chọn sai thì xem <a href='lesson-query-tuning-2-plan.html#row-goal-napas'>Phần 2 › row goal</a>.",
           setup="DECLARE @a BIGINT, @b VARCHAR(50), @c VARCHAR(50), @v BIGINT, @m BIGINT, @amt DECIMAL(18,5);",
           pairs=[("04a", "04b"), ("04c", "04d")])
p1 += quiz([("Cột INCLUDE có giúp seek không?", "Không. INCLUDE chỉ nằm ở leaf level, không có trong tầng trên và không theo thứ tự; lọc theo nó phải đọc các dòng lá."),
            ("Vì sao không INCLUDE luôn mọi cột cho chắc?", f"Index sẽ to gần bằng bảng (clustered {vn(int(SZ['PK_TRANSACTION_COMPARE_DETAIL'][2]))} page) và mọi INSERT/UPDATE phải ghi thêm — xem chi phí ghi ở mục selectivity.")])

# ---- Heap / RID
p1 += h2("heap-rid", "Heap và RID Lookup", "1:04:38,1:06:27,1:08:28")
p1 += (f'<p>Bảng không có clustered index là <b>heap</b>: dòng nằm theo thứ tự chèn, page không nối Prev/Next (bản sao heap ở demo 01h có <code>m_prevPage</code> = (0:0)). '
       f'Non-clustered index trên heap trỏ về dòng bằng <b>RID</b> (Row ID) = (file:page:slot), ví dụ <code>(1:…:6)</code>, và việc quay về bảng gọi là <b>RID Lookup</b>.</p>')
p1 += fig("fig-heap-rid", "Heap + RID: pointer là địa chỉ vật lý nên RID Lookup đọc thẳng 1 page.")
p1 += demo("1.000 dòng của lần đối soát 922, cần ORG_TRANS_AMOUNT: bảng có clustered (Key Lookup) vs bản sao heap <code>lab.cmp_heap</code> (RID Lookup), cùng index trên COMPARE_ID.",
           [("04e", f'Key Lookup chỉ có giá trị DETAIL_ID nên đi lại B-tree clustered (~3 page/dòng): {N("04e")} reads.'),
            ("04f", f'RID = (file:page:slot) chỉ thẳng page: ~1 page/dòng, {N("04f")} reads. <b>Ít reads hơn Key Lookup ~3 lần.</b>')],
           "Đừng bỏ clustered index để “lookup nhanh hơn”: cái giá của heap nằm ở scan, sort (không có thứ tự) và forwarding pointer khi UPDATE làm dòng dài ra.",
           setup="DECLARE @amt DECIMAL(18,5);", pairs=[("04e", "04f")])
p1 += quiz([("Vì sao RID Lookup ít reads hơn Key Lookup?", "RID là địa chỉ page:slot nên đọc thẳng 1 page; Key Lookup chỉ có giá trị key nên phải seek từ gốc cây clustered (3 tầng)."),
            ("Heap có Prev/Next không, ảnh hưởng gì?", "Không. Không đọc range theo thứ tự được; scan heap đi theo IAM (thứ tự cấp phát).")])

# ---- Selectivity
p1 += h2("do-chon-loc", "Độ chọn lọc (selectivity) và chi phí ghi của index", "1:09:48,1:11:41,1:13:12,1:18:16")
p1 += ('<p><b>Selectivity</b> = tỉ lệ dòng một điều kiện giữ lại. <code>RECONCILIATION_STATUS</code> chỉ có 4 giá trị, lệch mạnh: \'00\' 93,6 %, \'01\' và \'02\' mỗi giá trị 0,55 %, \'03\' 5,3 %. '
       '<code>ORG_FT</code> có 616.603 giá trị khác nhau trên 620.004 dòng — gần duy nhất. Thêm một index lab trên trạng thái (<code>lab_ix_status</code>) để xem optimizer xử lý từng giá trị.</p>')
p1 += fig("fig-selectivity", "Cùng index trên trạng thái: giá trị phổ biến → scan; giá trị hiếm → seek + lookup.")
p1 += demo("Tổng tiền theo từng trạng thái, và theo một mã giao dịch (index lab <code>lab_ix_status</code> trên RECONCILIATION_STATUS).",
           [("05a", f'\'00\' = 580.201 dòng (93,6 %): optimizer bỏ index, scan {N("05a")} reads.'),
            ("05a2", f'Ép dùng index: 580.201 Key Lookup = {N("05a2")} reads, gấp ~69 lần scan.'),
            ("05b", f'\'01\' = 3.401 dòng, dưới tipping point: seek + lookup {N("05b")} reads.'),
            ("05e", f'\'03\' = 33.001 dòng, quá tipping point: scan {N("05e")} reads.'),
            ("05c", f'Mã giao dịch gần duy nhất: {N("05c")} reads.')],
           "Index trên cột ít giá trị thường chỉ có ích khi query hỏi giá trị hiếm (lọc trạng thái lệch 01/02 — đúng việc màn hình đối soát làm). Còn tuỳ phân bố dữ liệu, độ rộng index và index có phủ đủ cột của query hay không.",
           setup="""CREATE INDEX lab_ix_status ON recon.TRANSACTION_COMPARE_DETAIL (RECONCILIATION_STATUS);
DECLARE @amt DECIMAL(18,5);
DECLARE @ft VARCHAR(200) = (SELECT ORG_FT FROM recon.TRANSACTION_COMPARE_DETAIL WHERE DETAIL_ID = 1000);""",
           pairs=[("05a", "05a2")])
p1 += h3("chi-phi-ghi", "Chi phí ghi của index", "1:11:41,1:13:12")
p1 += (f'<p>Mỗi index là một B-tree phải cập nhật khi INSERT/UPDATE/DELETE. Chèn 100.000 dòng (DETAIL_ID 200001–300000) vào bảng chỉ có PK: CPU {W1[0]} ms, elapsed {W1[1]} ms, {vn(int(WP["w_pk"][2]))} page. '
       f'Vào bảng có đủ 5 index như bản gốc: CPU {W2[0]} ms, elapsed {W2[1]} ms, {vn(int(WP["w_all"][2]))} page (demo 05w). Trong phép đo này CPU tăng ~{_ratio(W2[0], W1[0])} lần, elapsed ~{_ratio(W2[1], W1[1])} lần. Với job import, compare, cập nhật trạng thái hàng loạt của hệ thống đối soát, mỗi index thêm cho màn hình đọc là tiền trả bằng thời gian ghi và dung lượng.</p>')
p1 += quiz([("Vì sao lọc '00' bằng index lại đắt hơn scan dù index “đúng cột”?", f"580.201 lần Key Lookup × ~3 page = {N('05a2')} reads, so với đọc tuần tự {N('05a')} page."),
            ("Index trên RECONCILIATION_STATUS có đáng tạo cho màn hình đối soát không?", "Đứng một mình thì không nhiều giá trị: tốt hơn là composite (COMPARE_ID, RECONCILIATION_STATUS, …) như IX_COMPARE_STATUS_PAGE — xem mục composite.")])

# ---- SELECT *
p1 += h2("bay-select-star", "Ảnh hưởng của SELECT * tới việc dùng index", "1:25:59")
p1 += '<p><code>SELECT *</code> lấy cả 12 cột, kể cả <code>TAG NVARCHAR(MAX)</code>. Không index non-clustered nào chứa hết, nên mọi plan dùng index đều kéo theo lookup — hoặc optimizer bỏ index.</p>'
p1 += fig("fig-select-star", "Cùng điều kiện, chỉ khác danh sách cột.")
p1 += demo("200 dòng lệch (\'01\') của lần đối soát 931; rồi 95.000 dòng khớp của lần 759. <code>INTO #sink</code> giữ dữ liệu trong server.",
           [("06a", f'4 cột đều có trong IX_COMPARE_STATUS_PAGE: covering seek, {N("06a")} reads.'),
            ("06b", f'SELECT * cần 12 cột: optimizer chọn index hẹp IX_CMP_DETAIL_COMPARE và lookup cả 2.000 dòng của lần 931 rồi mới lọc trạng thái: {N("06b")} reads.'),
            ("06c", f'95.000 dòng × lookup quá đắt → scan cả bảng {N("06c")} reads.'),
            ("06d", f'Chỉ các cột cần: seek {N("06d")} reads.')],
           "Liệt kê đúng cột cần. Ngoài I/O, SELECT * còn làm plan đổi khi bảng thêm một cột rộng.",
           pairs=[("06a", "06b"), ("06c", "06d")])
p1 += quiz([("06b chỉ trả 200 dòng sao lại 2.000 Key Lookup?", "Điều kiện trạng thái không nằm trong IX_CMP_DETAIL_COMPARE nên phải lookup mọi dòng của COMPARE_ID 931 rồi mới lọc."),
            ("Có cách nào cho SELECT * dùng covering index?", "Chỉ khi index INCLUDE mọi cột — tức gần như nhân đôi bảng. Thường nên sửa query.")])

# ---- Composite
p1 += h2("composite", "Composite index và thứ tự cột khoá", "1:31:04,1:48:18,1:53:22,1:55:38")
p1 += ('<p>Index nhiều cột sắp như danh bạ: theo cột 1, trong cùng cột 1 theo cột 2, … <code>IX_COMPARE_STATUS_PAGE</code> sắp theo <code>COMPARE_ID</code>, rồi <code>RECONCILIATION_STATUS</code>, rồi <code>DETAIL_ID</code>. '
       'Điều kiện trên cột đầu (hoặc cột đầu + cột sau) cho một range liền → seek; điều kiện chỉ trên cột sau thì các key khớp nằm rải rác → phải scan.</p>')
p1 += fig("fig-composite", "Thứ tự (COMPARE_ID, STATUS, DETAIL_ID): seek được khi có cột đầu.")
p1 += demo("Đếm dòng theo các tổ hợp điều kiện trên index 3 cột (COMPARE_ID, STATUS, DETAIL_ID), rồi với index đảo thứ tự <code>lab_ix_status_compare (RECONCILIATION_STATUS, COMPARE_ID)</code>.",
           [("07a", f'Có hai cột đầu → một range 200 key liền: {N("07a")} reads.'),
            ("07b", f'Thiếu cột đầu → không biết bắt đầu ở đâu, scan cả index: {N("07b")} reads (SQL Server không có “skip scan”).'),
            ("07c", f'Chỉ cột đầu vẫn seek: {N("07c")} reads.'),
            ("07d", f'Index đảo thứ tự, STATUS đứng đầu → seek: {N("07d")} reads.'),
            ("07e", f'COMPARE_ID là range (BETWEEN) đứng trước STATUS: range rộng, {N("07e")} reads.'),
            ("07f", f'STATUS (=) đứng trước range COMPARE_ID: range hẹp nhất, {N("07f")} reads.')],
           "Đặt cột so sánh bằng trước, cột range/ORDER BY sau. Index (A, B) thay được index (A), không thay được (B).",
           pairs=[("07b", "07d"), ("07e", "07f")])
p1 += quiz([("Query lọc RECONCILIATION_STATUS = '02' không có COMPARE_ID: IX_COMPARE_STATUS_PAGE giúp được gì?", f"Chỉ là index hẹp hơn bảng để scan ({N('07b')} page thay vì 25.770), không seek được."),
            ("Index (A, B) có thay được index (B) không?", "Không — B không đứng đầu. Ngược lại (A, B) thay được (A)."),
            ("Vì sao IX_COMPARE_STATUS_PAGE để DETAIL_ID là key column thứ ba thay vì INCLUDE?", "Để dòng trong mỗi (COMPARE_ID, STATUS) đã sắp theo DETAIL_ID: ORDER BY DETAIL_ID + TOP 50 không cần Sort.")])
p1 += '<p class="next">Tiếp theo: <a href="lesson-query-tuning-2-plan.html">Phần 2. Query optimizer và execution plan →</a></p>'

page("lesson-query-tuning-1-index.html", 1, "Cấu trúc lưu trữ và index: page, B+ tree, lookup",
     "Đi từ đơn vị nhỏ nhất — một page 8 KB — lên B-tree, clustered và non-clustered index, Key Lookup, INCLUDE, heap, selectivity và composite index. Mỗi khái niệm chỉ dùng những gì đã giải thích trước nó, và đều được đo trên bảng chi tiết đối soát thật.",
     p1)

# =============================================================== PHẦN 2
p2 = summary([
    "Optimizer chọn plan theo <b>estimated rows</b> (cardinality) và cost model; ước sai làm tăng nguy cơ chọn plan tệ, dù index đúng.",
    f"Điều kiện phải để cột nguyên dạng mới seek được (SARGable): kiểu NVARCHAR từ JDBC biến seek {N('08i')} page thành scan {N('08h')} page; LIKE '%…%' trên TAG tốn {T('08j')} ms, full-text {T('08k')} ms (full-text tìm theo từ, không phải chuỗi con).",
    "Đọc plan phải sang trái theo dòng dữ liệu; Nested Loops cho ít dòng, Hash cho nhiều dòng chưa sắp, Merge khi hai phía đã sắp; subquery tương quan và TOP + ORDER BY là hai nơi row goal / lặp lại làm plan tệ."])
p2 += ('<p>Phần 1 cho thấy <i>các cách</i> đọc dữ liệu (seek, scan, lookup). Phần này trả lời <i>ai chọn</i> cách nào và dựa vào đâu, rồi đọc các plan của query thật trong '
       '<code>reconciliation-service</code>: màn hình chi tiết đối soát (<code>listCompareDetail</code>), tìm kiếm mã giao dịch, tính lại header.</p>')

p2 += h2("plan-don-gian", "Cấu trúc một execution plan")
p2 += ('<p>Trước khi hỏi optimizer chọn thế nào, cần đọc được thứ nó chọn. Lấy plan nhỏ nhất có hai toán tử đọc dữ liệu: tìm một mã giao dịch và lấy thêm cột ngoài index '
       '(<a href="lesson-query-tuning-1-index.html#v-03a">03a, Phần 1</a>). Như trong SSMS, dữ liệu chảy từ <b>phải sang trái</b>; rê chuột lên một toán tử (hoặc F4) để xem thuộc tính.</p>')
p2 += plan("03a", "Actual plan 03a: Index Seek trên IX_CMP_DETAIL_ORG_FT → Key Lookup vào clustered → Nested Loops ghép hai phía.")
_m = next(o for o in RES["13m"]["plans"][0]["ops"] if o["physical"] == "Index Seek")
p2 += table(["Thuộc tính trong plan", "Câu hỏi nó trả lời", "Ví dụ trong lab"], [
    ["Physical Operation", "Engine dùng thuật toán nào?", "03a: Index Seek, Key Lookup, Nested Loops"],
    ["Estimated Number of Rows", "Optimizer <i>nghĩ</i> có bao nhiêu dòng?", f"13m: ước {vn(_m['est_rows'])} dòng"],
    ["Actual Number of Rows", "Toán tử thật sự trả ra bao nhiêu dòng?", f"13m: thực {vn(_m['actual_rows'])} dòng — lệch {vn(_m['actual_rows'] / _m['est_rows'])} lần"],
    ["Actual Rows Read", "Phải đọc bao nhiêu dòng để ra số dòng đó?", f"13n: đọc {vn(RT('13n', 'Clustered Index Scan', 'ActualRowsRead'))} dòng, trả {vn(RT('13n', 'Clustered Index Scan', 'ActualRows'))} dòng"],
    ["Number of Executions", "Toán tử chạy bao nhiêu lần?", f"13k: Key Lookup chạy {vn(OP('13k', 'Key Lookup')['actual_execs'])} lần"],
    ["Seek Predicates", "Điều kiện nào dùng để <i>định vị</i> trong index?", "03a: <code>ORG_FT = @ft</code>"],
    ["Predicate", "Điều kiện nào chỉ <i>kiểm tra</i> sau khi đã đọc dòng?", "13n: <code>COMPARE_ID = @v</code> kiểm trên từng dòng của scan"],
    ["Estimated Subtree Cost", "Optimizer đánh giá chi phí ra sao (đơn vị trừu tượng, không phải giây)?", f"03a: {vn(RES['03a']['plans'][0]['est_cost'], 4)}"]])
p2 += ('<p>Hai cặp đáng nhìn trước tiên: <b>estimated / actual rows</b> (lệch nhiều lần thì plan được chọn cho một dữ liệu khác với thực tế) và '
       '<b>actual rows / actual rows read</b> (đọc nhiều mà trả ít nghĩa là điều kiện nằm ở Predicate, không dùng được để định vị).</p>')
p2 += quiz([("Actual Rows = 4 nhưng Actual Rows Read = 620.004 nói lên điều gì?", "Toán tử đọc cả bảng và lọc từng dòng: điều kiện là Predicate, không phải Seek Predicate — chưa có index (hoặc chưa dùng được index) cho điều kiện đó."),
            ("Key Lookup có Number of Executions = 500.000 tốn bao nhiêu page?", "Mỗi lần là một seek ~3 page vào clustered, nên ~1,5 triệu logical reads (13k).")])

p2 += h2("optimizer-cardinality", "Ước lượng cardinality và lựa chọn plan", "2:02:55,2:12:05")
p2 += ('<p><b>Query optimizer</b> (bộ tối ưu truy vấn) không chạy thử. Nó ước <b>cardinality</b> (số dòng qua mỗi toán tử) từ <b>statistics</b> (Phần 3), '
       'đưa vào cost model (chi phí I/O + estimated CPU) và chọn plan rẻ nhất trong số plan nó kịp thử. Plan chọn xong được lưu trong <b>plan cache</b> để dùng lại.</p>')
p2 += fig("fig-optimizer", "Từ câu SQL tới plan: ước số dòng → cost → chọn → cache.")
p2 += ('<aside class="callout"><p><b>Ví dụ đã gặp:</b> ở <a href="lesson-query-tuning-1-index.html#v-04c">Phần 1 › INCLUDE, demo 04c</a>, chỉ thêm cột ORG_TRANS_AMOUNT là optimizer bỏ seek + 50 Key Lookup '
       f'({N("04d")} reads) để scan clustered theo DETAIL_ID ({N("04c")} reads). Đó là lựa chọn đúng với số dòng <i>ước tính</i> (row goal: TOP 50 giả định dòng khớp rải đều) nhưng sai với dữ liệu thật. '
       'Plan là lời giải cho dữ liệu ước tính: khi actual khác estimate nhiều lần, tìm nguồn sai ước tính trước khi thêm index.</p></aside>')
p2 += quiz([("Vì sao TOP 50 có thể làm optimizer chọn scan?", "Row goal: nó tính chi phí để ra 50 dòng đầu, giả định dòng khớp phân bố đều; nếu dòng khớp dồn ở cuối thì giả định sai."),
            ("Cost trong plan có phải là giây không?", "Không. Là đơn vị trừu tượng của cost model; chỉ dùng để so plan với nhau.")])

p2 += h2("sargability", "SARGability của điều kiện lọc", "2:25:31,2:35:20")
p2 += ('<p>Index sắp theo <i>giá trị của cột</i>. Điều kiện so cột trần với một giá trị (<b>SARGable</b> — dùng được làm search argument) cho phép tìm nhị phân tới đầu range. '
       'Bọc cột trong hàm, hoặc để SQL Server phải đổi kiểu cột, thì nó phải tính cho mọi key. Thêm index lab <code>lab_ix_trans_date (ORG_TRANS_DATE)</code> để thử.</p>')
p2 += fig("fig-sarg", "Điều kiện nào giữ được thứ tự của index.")
p2 += demo("Đếm giao dịch ngày 13/07/2026 bằng nhiều cách viết (index lab <code>lab_ix_trans_date (ORG_TRANS_DATE)</code>).",
           [("08a", f'Range nửa mở trên cột trần → seek thẳng vào đầu range: {N("08a")} reads.'),
            ("08b", f'CONVERT trên cột: index sắp theo cột, không theo kết quả hàm → scan cả index {N("08b")} reads; ước tính còn sai ({E("08b", "Index Scan")}).'),
            ("08c", f'Ngoại lệ: SQL Server viết lại CAST(… AS DATE) thành range (dynamic seek) — {N("08c")} reads, bằng 08a. '
                    'Bằng chứng trong plan: <b>Constant Scan → Compute Scalar</b> tính hai mốc <code>Expr1006</code>/<code>Expr1007</code> bằng '
                    '<code>GetRangeThroughConvert(\'2026-07-13\', \'2026-07-13\')</code> (khoảng các giá trị DATETIME mà CAST sang DATE bằng 13/07); '
                    'Index Seek dùng <code>Seek Keys: ORG_TRANS_DATE &gt; Expr1006 AND ORG_TRANS_DATE &lt; Expr1007</code>, tức tương đương '
                    '<code>&gt;= \'2026-07-13\' AND &lt; \'2026-07-14\'</code>; điều kiện CAST gốc vẫn giữ làm <i>residual predicate</i> để kiểm từng dòng đọc ra. '
                    'Chỉ áp dụng cho CAST/CONVERT giữa các kiểu ngày giờ; CONVERT sang chuỗi (08b) hay YEAR()/MONTH() (08d) không được viết lại.'),
            ("08d", f'YEAR()/MONTH() trên cột → scan {N("08d")} reads.'),
            ("08e", f'Viết lại 08d thành range tháng → seek {N("08e")} reads.')],
           "Viết điều kiện ngày dạng nửa mở <code>&gt;= đầu AND &lt; đầu kế tiếp</code>; đừng dựa vào ngoại lệ CAST.",
           pairs=[("08a", "08b"), ("08d", "08e")])
p2 += demo("Tìm theo mã giao dịch như ô tìm kiếm của service: tiền tố, hậu tố, kiểu tham số, và tìm trong TAG.",
           [("08f", f'Tiền tố cố định → range [tiền tố, tiền tố kế): seek {N("08f")} reads.'),
            ("08g", f'Hậu tố: plan vẫn ghi “Index Seek” nhưng range là toàn bộ index — {N("08g")} reads.'),
            ("08h", f'Cột VARCHAR, tham số NVARCHAR (JDBC mặc định): NVARCHAR có độ ưu tiên kiểu cao hơn nên SQL Server đổi <i>cột</i> (CONVERT_IMPLICIT) → scan {N("08h")} reads. Kết quả này còn tuỳ collation của cột: có collation cho phép optimizer vẫn seek qua một range tính động, nên luôn kiểm plan thay vì nhớ quy tắc.'),
            ("08i", f'Ép tham số về VARCHAR như service đã sửa → seek {N("08i")} reads.'),
            ("08j", f'LIKE \'%…%\' trên TAG NVARCHAR(MAX): đọc {N("08j")} page và so chuỗi từng dòng, CPU {T("08j", "cpu_ms")} ms, elapsed {T("08j")} ms.'),
            ("08k", f'Full-text index (danh sách từ → dòng): {N("08k")} reads, {T("08k")} ms.')],
           "Ở Java: <code>sendStringParametersAsUnicode=false</code> hoặc CAST tham số về VARCHAR. Tìm theo từ trong văn bản dài thì cân nhắc full-text — nhưng full-text tìm theo từ / tiền tố của từ, không tìm chuỗi con bất kỳ như <code>LIKE '%…%'</code>, nên chỉ thay được khi nghiệp vụ thật sự là tìm từ.",
           setup="""DECLARE @ft  VARCHAR(200)  = (SELECT ORG_FT FROM recon.TRANSACTION_COMPARE_DETAIL WHERE DETAIL_ID = 1000);
DECLARE @pre VARCHAR(200)  = LEFT(@ft, 16) + '%';   -- tiền tố 16 ký tự
DECLARE @suf VARCHAR(200)  = '%' + RIGHT(@ft, 6);   -- hậu tố 6 ký tự
DECLARE @nft NVARCHAR(200) = @ft;                   -- như JDBC gửi String (NVARCHAR)
DECLARE @term NVARCHAR(400) = N'"' + @ft + N'*"';   -- full-text: tiền tố""",
           pairs=[("08h", "08i"), ("08j", "08k")], show=3)
p2 += callout("warn", "Hiểu lầm thường gặp", "<p>“Plan có chữ Seek là ổn.” — 08g là Index Seek đọc cả index. Luôn xem số dòng/page thực, không chỉ tên toán tử.</p>")
p2 += quiz([("Vì sao CONVERT_IMPLICIT nằm ở cột chứ không ở tham số?", "Quy tắc ưu tiên kiểu dữ liệu: NVARCHAR cao hơn VARCHAR, nên vế VARCHAR (cột) bị đổi lên — mọi key phải đổi trước khi so."),
            ("LIKE 'FT26%' có seek được không? LIKE '%123' thì sao?", "Tiền tố cố định thì có (range [FT26, FT27)). Hậu tố thì không có điểm bắt đầu — phải đọc hết.")])

p2 += h2("doc-plan", "Phân tích execution plan của truy vấn thực tế", "2:38:28,2:50:03,3:02:23")
p2 += ('<p>Plan là cây toán tử. Như trong SSMS, dữ liệu chảy từ <b>phải sang trái</b>: gốc (SELECT) ở bên trái. Lá đọc bảng/index, mỗi toán tử nhận dòng từ con, trả lên cha. '
       'Toán tử bên trái <i>kéo</i> từng dòng (mô hình iterator), nên <code>Top</code> có thể dừng cả cây sớm. Mỗi hộp có số dòng ước/thực, số lần chạy, cost %.</p>')
p2 += fig("fig-logical-order", "Thứ tự logic của câu SELECT và các toán tử của plan 09a.")
p2 += predict("Trang 1 và trang 400 (<code>OFFSET 19950</code>) của màn hình chi tiết đều trả 50 dòng. Trang 400 đọc bao nhiêu page so với trang 1? SQL Server có nhảy thẳng tới dòng thứ 19.951 được không?",
               f'<p>Trang 1: {N("09a")} reads; trang 400: {N("09b")} reads (~{vn(reads("09b") / reads("09a"))} lần). OFFSET không nhảy được: engine vẫn phải sinh rồi bỏ đi 19.950 dòng, '
               'và với số dòng lớn như vậy optimizer đổi hẳn sang Hash Join + Sort. Keyset pagination (<code>WHERE DETAIL_ID &gt; @last</code>) giữ chi phí như trang 1. Chi tiết ở 09a/09b dưới.</p>')
p2 += demo("Query <code>listCompareDetail</code> của service (LEFT JOIN hai phía nguồn, OFFSET/FETCH) — trang 1 và trang 400, cộng hai cách đếm tổng.",
           [("09a", f'Index Seek trên IX_COMPARE_STATUS_PAGE trả dòng đúng thứ tự (không Sort); Nested Loops seek PK VPB rồi Merchant; Top dừng ở 50. Seek ra 176 dòng, VPB bị seek 113 lần — các toán tử chạy trước Top một chút. {N("09a")} reads, {T("09a")} ms.'),
            ("09b", f'Trang 400 phải bỏ qua 19.950 dòng: optimizer đổi hẳn sang parallel plan + Hash Join + Sort, {N("09b")} reads, {T("09b")} ms, cấp {vn(RES["09b"]["plans"][0]["memory_grant_kb"] / 1024)} MB bộ nhớ.'),
            ("09c", f'Đếm tổng bằng cách đếm lại chi tiết: {N("09c")} reads.'),
            ("09d", f'Đọc tổng đã lưu ở header: {N("09d")} reads.'),
            ("09e", f'Đếm theo ngày và trạng thái (báo cáo): scan {N("09e")} reads.')],
           "OFFSET sâu đắt dần theo trang — phân trang theo key (<code>WHERE DETAIL_ID &gt; @last</code>) giữ chi phí như trang 1. Tổng số dòng nên lấy từ header đã tính sẵn.",
           setup="DECLARE @a BIGINT, @st VARCHAR(50), @ts VARCHAR(50), @rv VARCHAR(50), @vft VARCHAR(200), @vamt DECIMAL(18,5), @mtr VARCHAR(200), @mamt DECIMAL(18,5), @n BIGINT;",
           pairs=[("09a", "09b"), ("09c", "09d")])
p2 += quiz([("Trong 09a vì sao không có toán tử Sort dù có ORDER BY?", "Index Seek trên (COMPARE_ID, STATUS, DETAIL_ID) với COMPARE_ID và STATUS cố định trả dòng đã theo DETAIL_ID."),
            ("Đọc plan bắt đầu ở đâu?", "Toán tử lá bên phải (đọc dữ liệu), đi theo mũi tên sang trái; xem độ dày mũi tên và cặp số ước/thực ở mỗi hộp.")])

p2 += h2("join-vat-ly", "Các thuật toán join vật lý", "3:27:07,3:33:58,3:38:41")
p2 += ('<p>Cùng một <code>JOIN</code> logic, engine có ba thuật toán: <b>Nested Loops</b> (mỗi dòng ngoài → tìm bên trong, hợp ít dòng + bên trong có index), '
       '<b>Hash Match</b> (dựng hash table từ phía nhỏ — build — rồi dò bằng phía kia — probe; hợp nhiều dòng chưa sắp, cần bộ nhớ), '
       '<b>Merge Join</b> (hai phía đã sắp theo join key, đọc cả hai cùng lúc trong một lượt). SQL Server 2017+ còn có <b>Adaptive Join</b>: quyết định Hash hay Loops lúc chạy theo số dòng thật.</p>')
_r10 = lambda lab, t: RES[lab]["tables"][t]["logical_reads"]
_per_seek = vn(_r10("10c", "TRANSACTION_VPB_DETAIL") / 500000, 2)
p2 += ('<p><b>Độ phức tạp</b>, với <i>N</i> = số dòng phía ngoài (outer, hoặc build của Hash), <i>M</i> = số dòng phía trong (inner, hoặc probe). '
       'Cơ số log của B+ tree là số key trên một page (hàng trăm), nên log<sub>fanout</sub> M chỉ là <b>3–4</b> với bảng vài trăm nghìn tới vài triệu dòng — đúng bằng số tầng cây ở Phần 1.</p>')
p2 += table(["Thuật toán", "Thời gian", "Bộ nhớ thêm", "Điều kiện", "Số đo trong lab"], [
    ["Nested Loops, bên trong <b>có index</b>", "O(N · log M)", "O(1)", "N nhỏ",
     f'10c: N = 500.000 dòng → {vn(_r10("10c", "TRANSACTION_VPB_DETAIL"))} reads ở VPB = {_per_seek} page mỗi seek (độ sâu cây); 10a: N = 50 → {N("10a")} reads'],
    ["Nested Loops, bên trong <b>không có index</b>", "O(N · M)", "O(1)", "gần như không bao giờ đáng chọn",
     "không đo: 500.000 × 616.603 ≈ 3·10<sup>11</sup> lần so; optimizer sẽ chọn Hash hoặc dựng index spool tạm thay vì vậy"],
    ["Merge Join, hai phía <b>đã sắp</b> theo join key", "O(N + M)", "O(1) (nhiều-nhiều: worktable)", "có index cùng thứ tự ở cả hai phía",
     f'10e: mỗi bảng đọc một lượt ({vn(_r10("10e", "TRANSACTION_COMPARE_DETAIL"))} + {vn(_r10("10e", "TRANSACTION_VPB_DETAIL"))} reads), grant {vn(RES["10e"]["plans"][0]["memory_grant_kb"] / 1024, 1)} MB'],
    ["Merge Join, phải <b>sort trước</b>", "O(N log N + M log M)", "O(N + M) cho sort", "lúc này thường thua Hash", "chi phí Sort xem demo 18"],
    ["Hash Match (Hash Join)", "O(N + M)", "O(N): hash table của phía build (phía nhỏ)", "nhiều dòng, chưa sắp, có bộ nhớ",
     f'10f: cùng reads với 10e, nhưng grant {vn(RES["10f"]["plans"][0]["memory_grant_kb"] / 1024, 1)} MB; 10b: cấp {vn(RES["10b"]["plans"][0]["memory_grant_kb"] / 1024, 1)} MB']])
p2 += ('<p>Đọc bảng theo cách của dân thuật toán: <b>Nested Loops có index</b> là “N lần tìm nhị phân” — rẻ khi N nhỏ, nhưng tuyến tính theo N nên N = 500.000 thành 1,5 triệu page; '
       '<b>Hash</b> và <b>Merge</b> là tuyến tính theo N + M — mỗi bảng đọc đúng một lượt, bất kể khớp bao nhiêu dòng. '
       'Điểm hoà giữa hai nhóm: N · log M ≈ N + M, tức khi N vượt cỡ M / log M (vài phần trăm của M) thì Hash/Merge rẻ hơn — cùng logic với tipping point của Key Lookup. '
       'Big-O bỏ qua hằng số, nên còn hai điều nó không nói: Hash tốn <b>bộ nhớ</b> (memory grant, spill nếu ước sai) và mỗi seek của Loops là truy cập ngẫu nhiên, còn scan của Hash/Merge là đọc tuần tự.</p>')
p2 += fig("fig-join-tree", "Cây quyết định chọn thuật toán join; số dưới mỗi lá là demo 10 trên dữ liệu đối soát.")
p2 += fig("fig-joins", "Ba kiểu join trên join chi tiết ⋈ VPB ⋈ Merchant.")
p2 += demo("Join chi tiết với hai phía nguồn cho 50 dòng, cho cả lần đối soát 760 (500.000 dòng, như xuất Excel), ép Loops, và join toàn bảng khi hai phía đã sắp (index lab <code>lab_ix_cmp_vpb (VPB_DETAIL_ID)</code>).",
           [("10a", f'50 dòng → Nested Loops, mỗi dòng một seek PK hai phía: {N("10a")} reads.'),
            ("10b", f'500.000 dòng → Adaptive Join chọn Hash: VPB/Merchant scan một lượt, cấp {vn(RES["10b"]["plans"][0]["memory_grant_kb"] / 1024)} MB, {T("10b")} ms.'),
            ("10c", f'Ép LOOP JOIN: 1 triệu seek, {N("10c")} reads, {T("10c")} ms.'),
            ("10d", f'1.000 dòng: optimizer tự chọn Loops, {N("10d")} reads.'),
            ("10e", f'Hai phía đã sắp theo DETAIL_ID → Merge Join, {T("10e")} ms (nhiều-nhiều, cần worktable, single-thread).'),
            ("10f", f'Ép Hash cùng dữ liệu: {T("10f")} ms. <b>Hash nhanh hơn Merge trên dữ liệu này.</b>')],
           "Không có join “tốt nhất”: Loops cho vài trăm dòng, Hash cho hàng trăm nghìn. Plan sai join thường vì ước sai số dòng — sửa ước tính, đừng ép hint.",
           pairs=[("10b", "10c"), ("10e", "10f")])
p2 += quiz([("Theo Big-O, khi nào Nested Loops (có index) thắng Hash Join?", "Khi N · log M < N + M, tức N nhỏ so với M: vài chục, vài nghìn dòng ngoài với bảng trong hàng trăm nghìn dòng (10a, 10d). Khi N lên tới cỡ M (10c), Loops đọc gấp " + vn(sum(v["logical_reads"] for v in RES["10c"]["tables"].values()) / sum(v["logical_reads"] for v in RES["10b"]["tables"].values())) + " lần Hash (10b)."),
            ("Vì sao ép LOOP JOIN cho 500.000 dòng chậm?", "Mỗi dòng ngoài là một seek 3 page vào mỗi bảng: ~1 triệu seek ≈ 3 triệu page, so với một lượt scan ~24.000 page."),
            ("Hash Match cần gì mà Nested Loops không cần?", "Memory grant cho hash table; thiếu thì tràn xuống tempdb (spill).")])

p2 += h2("aggregate", "Thuật toán gom nhóm: Hash Aggregate và Stream Aggregate", "3:48:26,3:56:54")
p2 += ('<p>GROUP BY cũng có hai thuật toán. <b>Stream Aggregate</b> cần dòng đã sắp theo cột nhóm: đếm cho tới khi key đổi thì xuất nhóm — gần như không tốn bộ nhớ. '
       '<b>Hash Aggregate</b> giữ một hash table các nhóm, nhận dòng theo thứ tự bất kỳ.</p>')
p2 += fig("fig-aggregate", "Đếm chi tiết theo trạng thái: thứ tự index quyết định kiểu aggregate.")
p2 += demo("Đếm theo trạng thái; theo (COMPARE_ID, trạng thái); theo ngày; và tính lại header như <code>recomputeCompareHeader</code>.",
           [("11a", f'Nhóm theo cột thứ hai của index → dòng đến lộn xộn → Hash Aggregate, grant {vn(RES["11a"]["plans"][0]["memory_grant_kb"])} KB, {T("11a")} ms.'),
            ("11b", f'Nhóm đúng thứ tự index → Stream Aggregate, grant 0, {T("11b")} ms. <b>Không nhanh hơn Hash Aggregate (44 nhóm, single-thread)</b> — ưu điểm thật là không cần bộ nhớ.'),
            ("11c", f'Theo ngày (không có index) → scan clustered + Hash: {N("11c")} reads.'),
            ("11d", f'Tính lại header lần 760 cần ORG_TRANS_AMOUNT → scan clustered {N("11d")} reads.'),
            ("11e", f'Lần 922 (1.000 dòng) → seek + lookup {N("11e")} reads.')],
           "Muốn Stream Aggregate thì cần index có cột nhóm ở đầu. Tổng theo lần đối soát nên tính một lần lúc ghi và lưu ở header (như service đang làm).",
           pairs=[("11a", "11b")])
p2 += quiz([("Vì sao 11a là Hash dù đọc từ index có cột trạng thái?", "Cột trạng thái đứng thứ hai: trong index, dòng sắp theo COMPARE_ID trước nên các '00' không liền nhau."),
            ("Stream Aggregate có cần memory grant không?", "Không (11b grant 0): nó chỉ giữ bộ đếm của nhóm hiện tại.")])

p2 += h2("correlated-cte", "Subquery tương quan và phép khử tương quan", "3:58:06,4:05:10,4:08:10")
p2 += ('<p>Bài toán: lấy các giao dịch đúng thời điểm cuối cùng của mỗi ngày (cut-off) trong 6 lần đối soát 922–927 (bản sao <code>lab.cmp_days</code>, 6.000 dòng, 5.922 thời điểm khác nhau). '
       '<b>Subquery tương quan</b> (correlated) tham chiếu dòng ngoài, nên về logic phải chạy lại cho mỗi dòng ngoài. Bản viết lại dùng <b>CTE</b> chứa <code>GROUP BY</code>: gom MAX theo ngày một lần trong plan rồi JOIN.</p>')
p2 += fig("fig-correlated", "Subquery tương quan chạy lại 5.922 lần; CTE scan hai lượt.")
p2 += demo("Cùng kết quả bằng subquery tương quan (optimizer của SQL Server 2019 — compat 150, rồi của SQL Server 2022 — compat 160), bằng CTE và window function; trên 6.000 dòng rồi cả bảng.",
           [("12a", f'Optimizer SQL Server 2019 (compat 150): phần bên trong chạy lại 5.922 lần (Row Count Spool chỉ cứu dòng trùng thời điểm): {N("12a")} reads, {T("12a")} ms.'),
            ("12c", f'CTE chứa GROUP BY: gom MAX theo ngày một lần rồi Hash Join: {N("12c")} reads, {T("12c")} ms.'),
            ("12b", f'Cùng câu 12a với optimizer SQL Server 2022 (compat 160): tự gỡ tương quan, {T("12b")} ms. <b>Ở SQL Server 2022 (compat 160), subquery tương quan nhanh như CTE.</b>'),
            ("12d", f'Cả bảng 620.004 dòng, subquery: {T("12d")} ms.'),
            ("12e", f'Cả bảng, CTE: {T("12e")} ms.'),
            ("12f", f'Cả bảng, window MAX() OVER (PARTITION BY ngày): {T("12f")} ms.')],
           "Viết dạng tính-một-lần (CTE/JOIN hoặc window) để không phụ thuộc vào việc optimizer có gỡ được tương quan hay không. CTE không tự lưu kết quả — lợi ích đến từ GROUP BY trước JOIN.",
           setup="DECLARE @n INT;", pairs=[("12a", "12c")])
p2 += quiz([("Row Count Spool trong 12a làm gì?", "Lưu kết quả bên trong cho giá trị ngoài vừa gặp; dòng ngoài kế tiếp trùng giá trị thì dùng lại, khác thì chạy lại."),
            ("Vì sao 12b nhanh dù cùng câu SQL với 12a?", "Optimizer SQL Server 2022 (compat 160) viết lại subquery thành join + aggregate (decorrelation), y như CTE.")])
p2 += h2("cte-tai-cao", "Chi phí thực thi của CTE")
p2 += ('<p>Nhận định hay gặp: “dùng CTE dễ gây tải cao, nên tránh”. Demo 16 kiểm tra trực tiếp. Cơ chế cần biết trước: CTE không đệ quy (<code>WITH s AS (…)</code>) '
       'chỉ là <b>tên đặt cho một subquery</b>. SQL Server không lưu kết quả CTE vào đâu cả; optimizer thay định nghĩa CTE vào mỗi chỗ nó được dùng (inline) rồi tối ưu cả câu như một khối.</p>')
p2 += predict("Câu tổng hợp theo lần đối soát viết bằng CTE và viết bằng derived table (subquery trong FROM): câu nào đọc nhiều page hơn?",
              f'<p>Bằng nhau: <b>{N("16a")}</b> và <b>{N("16b")}</b> logical reads, cùng một plan. CTE không có chi phí riêng.</p>')
p2 += fig("fig-cte-cost", "Kết quả demo 16 (thang log): CTE chỉ tốn thêm khi bị dùng nhiều lần (16c) hoặc khi là CTE đệ quy (16e).")
p2 += demo("So cùng một phép tổng hợp viết bằng CTE, derived table, CTE dùng hai lần, #temp tính một lần; và CTE đệ quy với cách set-based.",
           [("16a", f'CTE dùng một lần: clustered scan, {N("16a")} reads, {T("16a")} ms.'),
            ("16b", f'Derived table cùng logic: <b>cùng plan, cùng {N("16b")} reads</b>. Với optimizer, hai cách viết là một.'),
            ("16g", f'Cùng CTE nhưng câu ngoài không dùng <code>amt</code>: optimizer bỏ luôn <code>SUM(ORG_TRANS_AMOUNT)</code> và đọc index hẹp, chỉ {N("16g")} reads. '
                    'Bằng chứng CTE được inline: phần không ai dùng thì không được tính.'),
            ("16c", f'CTE được nhắc tới hai lần (lọc nhóm có <code>amt</code> lớn hơn trung bình của chính nó): bảng bị scan <b>hai lần</b>, {N("16c")} reads, {T("16c")} ms.'),
            ("16d", f'Lưu kết quả tổng hợp một lần vào <code>#s</code> rồi dùng hai lần: {N("16d", "TRANSACTION_COMPARE_DETAIL")} reads trên bảng gốc + vài page của #s.'),
            ("16e", f'CTE <b>đệ quy</b> sinh 100.000 số: mỗi vòng lặp một dòng qua Table Spool, <b>{N("16e")}</b> reads trên worktable, {T("16e")} ms.'),
            ("16f", f'Cùng việc bằng <code>GENERATE_SERIES</code> (SQL Server 2022): {T("16f")} ms, không đọc page nào.')],
           "Nhận định “CTE gây tải cao” <b>sai nếu hiểu là chính CTE tốn kém</b>: CTE dùng một lần đọc y như subquery tương đương (16a = 16b), và ở demo 12 bản CTE còn nhanh hơn subquery tương quan. "
           "Nhận định <b>đúng trong hai trường hợp cụ thể</b>: (1) CTE được nhắc tới nhiều lần trong câu — mỗi lần là một lần tính lại (16c gấp đôi 16a); khi phần tính toán nặng, lưu một lần vào #temp (16d); "
           "(2) CTE đệ quy xử lý từng dòng qua worktable (16e) — hợp với cây phân cấp nhỏ, không hợp để sinh dãy số hay thay vòng lặp trên dữ liệu lớn. "
           "Nguyên nhân tải cao thường là thứ bên trong CTE (thiếu index, hàm trên cột, scan lớn) chứ không phải từ khoá <code>WITH</code>.",
           setup="DECLARE @a INT, @b BIGINT, @c DECIMAL(38,5);", pairs=[("16a", "16b"), ("16c", "16d"), ("16e", "16f")], show=3)
p2 += '<div class="source"><b>Tài liệu chính thống</b>: <a href="https://learn.microsoft.com/en-us/sql/t-sql/queries/with-common-table-expression-transact-sql" target="_blank" rel="noopener">WITH common_table_expression</a> — CTE là một tập kết quả có tên, chỉ sống trong một câu lệnh; mục Usage guidelines ghi rõ kết quả của CTE <b>không được materialize</b> (đúng với 16a = 16b, 16c đọc gấp đôi). Phần CTE đệ quy: giới hạn <code>MAXRECURSION</code> mặc định 100, 0 là không giới hạn. <a href="https://learn.microsoft.com/en-us/sql/relational-databases/query-processing-architecture-guide#worktables" target="_blank" rel="noopener">Worktables</a> — spool dùng worktable trong tempdb (nguồn của 600.001 reads ở 16e).</div>'
p2 += quiz([("CTE có được SQL Server lưu kết quả lại để dùng cho lần nhắc tới thứ hai không?", f"Không. Mỗi lần nhắc tới là một lần tính lại: 16c đọc {N('16c')} page, gấp đôi 16a. Muốn tính một lần thì lưu vào #temp."),
            ("Vì sao 16g chỉ đọc 3.713 page dù CTE có SUM(ORG_TRANS_AMOUNT)?", "CTE được inline vào câu ngoài; câu ngoài không dùng cột amt nên optimizer bỏ phép SUM và chọn index hẹp (COMPARE_ID, STATUS, DETAIL_ID).")])

p2 += h2("row-goal-napas", "Nghiên cứu tình huống: row goal trong phân trang NAPAS")
p2 += ('<p>Case này dùng cùng lúc những gì đã học: composite index (Phần 1), Key Lookup, estimated rows và row goal, Sort. '
       'Bảng NAPAS 2,96 triệu dòng, query thật của service.</p>')
p2 += predict('Service phân trang NAPAS theo <code>COMPARE_ID = 930 ORDER BY DETAIL_ID</code>, lấy 50 dòng. Comment trong code nói đổi sang '
              '<code>ORDER BY COMPARE_ID, DETAIL_ID</code> đưa thời gian từ 9,4 s về 1 ms. Trên bản sao, cách sửa đó giảm được bao nhiêu logical reads?',
              f'<p>Không giảm: cả hai cách đều {N("07n1")} reads. Đoạn dưới giải thích vì sao và cách nào thật sự giảm.</p>')
p2 += ('<p><b>Bối cảnh.</b> Query thật: <code>WHERE COMPARE_ID = 930 ORDER BY DETAIL_ID</code>, lấy 50 dòng, không lọc trạng thái. '
       'Comment trong code ghi: đổi sang <code>ORDER BY COMPARE_ID, DETAIL_ID</code> thì từ 9,4 s còn 1 ms. Đo lại trên bản sao:</p>')
p2 += table(["", "Cách chạy", "Plan", "Logical reads", "Elapsed"], [
    ["07n1", "như service: <code>ORDER BY DETAIL_ID</code>", "scan clustered, dừng khi đủ 50 dòng (row goal)", f'<b>{N("07n1")}</b>', f'{T("07n1")} ms'],
    ["07n2", "cách sửa trong comment: <code>ORDER BY COMPARE_ID, DETAIL_ID</code>", "vẫn scan clustered", f'<b>{N("07n2")}</b>', f'{T("07n2")} ms'],
    ["07n3", "07n1 + <code>USE HINT (\'DISABLE_OPTIMIZER_ROWGOAL\')</code>", "seek <code>IX_NAPAS_CMP_HDR</code> + Sort", N("07n3"), f'{T("07n3")} ms'],
    ["07n4", "07n1 + ép <code>WITH (INDEX(IX_NAPAS_CMP_HDR))</code>", "seek + 50 Key Lookup", f'<b>{N("07n4")}</b>', f'{T("07n4")} ms']])
p2 += ('<p><b>Vì sao đổi ORDER BY không giúp:</b> không index nào vừa cho sẵn thứ tự DETAIL_ID trong COMPARE_ID, vừa có đủ cột cần lấy.</p><ul>'
       '<li><code>IX_COMPARE_STATUS_PAGE</code> (COMPARE_ID, STATUS, …): STATUS chen giữa, nên khi không lọc STATUS thì DETAIL_ID không còn theo thứ tự.</li>'
       '<li><code>IX_NAPAS_CMP_HDR</code> (COMPARE_ID, + DETAIL_ID ẩn vì là clustered key): đúng thứ tự, nhưng thiếu cột → cần Key Lookup.</li></ul>'
       '<p><b>Vì sao optimizer chọn scan:</b> row goal giả định các dòng của 930 rải đều trong bảng, nên scan theo DETAIL_ID “sẽ sớm gặp đủ 50 dòng” và trông rẻ hơn seek + lookup. '
       'Thực tế 930 nằm cuối bảng 2,96 triệu dòng, scan phải đi gần hết. Tắt row goal (07n3) hoặc ép index (07n4) đều về vài trăm reads.</p>')
p2 += demo("Trang 1 của lần đối soát NAPAS 930 (100.000 dòng, cuối bảng 2,96 triệu dòng), không lọc trạng thái — như service đang gọi.",
           [("07n1", f'ORDER BY DETAIL_ID + TOP: row goal → scan clustered theo DETAIL_ID tới khi gặp đủ dòng của 930: {N("07n1")} reads, {T("07n1")} ms.'),
            ("07n2", f'Đổi sang ORDER BY COMPARE_ID, DETAIL_ID (cách sửa trong code): vẫn scan {N("07n2")} reads, vì không index nào vừa cho thứ tự đó vừa phủ cột.'),
            ("07n3", f'Tắt row goal: optimizer tính đủ 100.000 dòng → seek IX_NAPAS_CMP_HDR + Sort, {N("07n3")} reads, {T("07n3")} ms.'),
            ("07n4", f'Ép IX_NAPAS_CMP_HDR (COMPARE_ID): key đã theo DETAIL_ID trong mỗi COMPARE_ID, 50 Key Lookup, {N("07n4")} reads.')],
           "Đổi ORDER BY không đủ khi query không lọc trạng thái: cần index (COMPARE_ID, DETAIL_ID) phủ đủ cột, hoặc tắt row goal cho query này.",
           setup="DECLARE @a BIGINT, @b VARCHAR(50), @v BIGINT, @m BIGINT;",
           pairs=[("07n1", "07n2"), ("07n3", "07n4")])
p2 += callout("warn", "Phát hiện cho service", "<p>Đổi ORDER BY không đủ khi query không lọc trạng thái. Cần index (COMPARE_ID, DETAIL_ID) phủ đủ cột, hoặc gợi ý tắt row goal cho query này. Đây là đề xuất, chưa đụng DB thật.</p>")
p2 += quiz([("Vì sao đổi ORDER BY sang COMPARE_ID, DETAIL_ID không giúp ở bản sao?", "Không index nào vừa cho đúng thứ tự đó vừa phủ đủ cột: IX_COMPARE_STATUS_PAGE có STATUS chen giữa, IX_NAPAS_CMP_HDR thiếu cột nên cần lookup."),
            ("Tắt row goal làm gì với ước tính?", "Optimizer tính chi phí cho toàn bộ dòng khớp (100.000) thay vì 50 dòng đầu, nên seek + Sort trở nên rẻ hơn scan dừng sớm.")])
p2 += '<p class="next">Tiếp theo: <a href="lesson-query-tuning-3-stats.html">Phần 3. Statistics, đơn vị thực thi và quy trình tuning →</a></p>'
page("lesson-query-tuning-2-plan.html", 2, "Query optimizer và execution plan",
     "Optimizer chọn plan theo estimated rows; điều kiện không SARGable, row goal của TOP, cách join và gom nhóm, subquery tương quan — đọc trên plan thật của query trong reconciliation-service.",
     p2)

official = [
    ('Page and Extent Architecture Guide', 'pages-and-extents-architecture-guide', 'Page 8 KB, header 96 byte, slot array: nền tảng để hiểu logical reads.', 'Phần 1 · Page 8 KB'),
    ('Index Architecture and Design Guide', 'sql-server-index-design-guide', 'B+ tree, clustered/nonclustered, row locator là clustered key hoặc RID; thứ tự cột key và selectivity.', 'Phần 1 · B-tree, lookup, composite'),
    ('Create Indexes with Included Columns', 'indexes/create-indexes-with-included-columns', 'INCLUDE ở leaf level giúp covering; cột INCLUDE không tham gia search key, index rộng làm tăng chi phí ghi.', 'Phần 1 · INCLUDE, SELECT *'),
    ('sys.dm_db_index_physical_stats', 'system-dynamic-management-views/sys-dm-db-index-physical-stats-transact-sql', 'Ý nghĩa index_depth, index_level, page_count dùng trong demo 01 để kiểm độ sâu và số page.', 'Phần 1 · B-tree thật'),
    ('Cardinality Estimation', 'performance/cardinality-estimation-sql-server', 'Ước tính số dòng từ histogram là đầu vào cho cost model và lựa chọn plan.', 'Phần 2 · Optimizer'),
    ('Index Architecture and Design Guide · SARGability', 'sql-server-index-design-guide', 'Search argument dùng index; index cho cột ít giá trị khác nhau có thể không cải thiện query.', 'Phần 1–2 · Selectivity, SARGability'),
    ('Display and Save Execution Plans', 'performance/display-and-save-execution-plans', 'Estimated plan không chạy query; actual plan có thông tin lúc thực thi và warnings.', 'Phần 2 · Đọc plan'),
    ('Logical and Physical Showplan Operator Reference', 'showplan-logical-and-physical-operators-reference', 'Ý nghĩa Seek/Scan, Key/RID Lookup, Hash/Stream Aggregate và toán tử trong plan.', 'Phần 2 · Plan, aggregate'),
    ('Joins', 'performance/joins', 'Cơ chế Nested Loops, Hash Match build/probe và Merge Join; lựa chọn phụ thuộc đầu vào.', 'Phần 2 · Join vật lý'),
    ('Memory management architecture guide', 'memory-management-architecture-guide', 'Buffer pool giữ page 8 KB đọc từ database; đọc page qua buffer cache.', 'Phần 0 · Không cache kết quả (15)'),
    ('Result set caching (Azure Synapse)', 'https://learn.microsoft.com/en-us/azure/synapse-analytics/sql-data-warehouse/performance-tuning-result-set-caching', 'Cache kết quả là tính năng của Synapse dedicated SQL pool; cú pháp ALTER DATABASE SET của SQL Server không có RESULT_SET_CACHING.', 'Phần 0 · Không cache kết quả (15)'),
    ('WITH common_table_expression', '../t-sql/queries/with-common-table-expression-transact-sql', 'Kết quả CTE không được materialize; MAXRECURSION mặc định 100. Lợi ích demo 12 đến từ GROUP BY trước JOIN; demo 16 đo chi phí khi dùng 2 lần và khi đệ quy.', 'Phần 2 · CTE (12, 16)'),
    ('table (Transact-SQL)', '../t-sql/data-types/table-transact-sql', 'Table variable không chỉ nằm trong bộ nhớ, không có statistics, không bị rollback, sống trong batch/proc/function.', 'Phần 3 · #temp vs @table (17)'),
    ('Table variable deferred compilation', 'performance/intelligent-query-processing-details#table-variable-deferred-compilation', 'Từ SQL Server 2019 (compat ≥ 150) dùng số dòng thật của table variable nhưng không thêm column statistics.', 'Phần 3 · #temp vs @table (17)'),
    ('tempdb database', 'databases/tempdb-database', 'tempdb chứa temp table, table variable, worktable của spool.', 'Phần 3 · #temp vs @table (17)'),
    ('Statistics', 'statistics/statistics', 'AUTO_CREATE_STATISTICS, AUTO_UPDATE_STATISTICS và ngưỡng động từ SQL Server 2016 (compatibility level ≥ 130).', 'Phần 3 · Statistics'),
    ('DBCC SHOW_STATISTICS', '../t-sql/database-console-commands/dbcc-show-statistics-transact-sql', 'Histogram tối đa 200 bước; RANGE_HI_KEY, EQ_ROWS, RANGE_ROWS, AVG_RANGE_ROWS.', 'Phần 3 · Histogram'),
    ('Query Processing Architecture Guide', 'query-processing-architecture-guide', 'Plan cache và parameter sensitivity khi compile stored procedure/query có tham số.', 'Phần 3 · Procedure'),
    ('Scalar UDF Inlining', 'user-defined-functions/scalar-udf-inlining', 'UDF có thể được gọi theo từng dòng; inlining đưa logic vào plan để optimizer nhìn thấy.', 'Phần 3 · UDF'),
    ('Tune Nonclustered Indexes with Missing Index Suggestions', 'indexes/tune-nonclustered-missing-index-suggestions', 'Gợi ý missing index có giới hạn, cần cân nhắc index hiện có và chi phí INCLUDE.', 'Phần 2–3 · Plan, checklist'),
]

# =============================================================== PHẦN 3
p3 = summary([
    f"Statistics = histogram ≤ 200 bước + density; COMPARE_ID 752 ước đúng 4 dòng, nhưng khi giá trị chưa biết lúc compile (JOIN, biến cục bộ) optimizer dùng density → ước 5.794 hay 51.667 cho mọi giá trị.",
    f"Plan được cache theo tham số đầu tiên (parameter sniffing): plan của 752 dùng lại cho 760 tốn {N('13k')} reads; RECOMPILE / resolve giá trị trước sửa được. ROLLBACK vẫn tăng modification_counter và có thể kích hoạt cập nhật stats lấy mẫu.",
    f"Scalar UDF không inline chạy từng dòng ({T('14b')} ms so với {T('14a')} ms inline); checklist cuối gom triệu chứng → cách sửa → số đo trước/sau."])
p3 += predict("SQL Server chưa chạy query. Vậy với <code>WHERE COMPARE_ID = 752</code> và <code>WHERE COMPARE_ID = 760</code>, nó lấy đâu ra số dòng ước tính để chọn plan? Và nếu hai giá trị cần hai plan khác nhau thì sao?",
               "<p>Từ <b>statistics</b>: histogram ghi 752 có 4 dòng, 760 có 500.000 (13h). Thấy giá trị lúc compile thì optimizer chọn seek cho 752, scan cho 760. "
               "Rắc rối đến khi plan của giá trị này được dùng lại cho giá trị kia — parameter sniffing, mục dưới.</p>")
p3 += h2("statistics", "Statistics và ước lượng số dòng", "4:13:07,4:19:13,4:24:12")
p3 += (f'<p>Mỗi index có một bộ <b>statistics</b> trên cột đầu; cột không có index mà xuất hiện trong WHERE thì SQL Server tự tạo (<code>_WA_Sys_…</code>, lấy mẫu: 13b — '
       f'{vn(int(STAT_A[-1][3])) if STAT_A else "48.106"} dòng mẫu trên 620.004). Một bộ stats gồm <b>histogram</b> (tối đa 200 bước, mỗi bước: RANGE_HI_KEY, EQ_ROWS = số dòng đúng bằng key đó, RANGE_ROWS = số dòng nằm giữa hai bước) '
       f'và <b>density</b> = 1 / số giá trị khác nhau. Stats của <code>IX_CMP_DETAIL_COMPARE</code> (FULLSCAN): 12 bước, density COMPARE_ID = 0,0833 (= 1/12).</p>')
p3 += fig("chart-histogram", "Histogram COMPARE_ID (13h): 12 bước, thang log. 752 có 4 dòng, 760 có 500.000. Vạch đỏ: ước tính khi không biết giá trị (density × số dòng).")
p3 += table(["COMPARE_ID", "EQ_ROWS", "", "COMPARE_ID", "EQ_ROWS"],
            [[HIST[i][1], vn(float(HIST[i][3])), "", HIST[i + 6][1], vn(float(HIST[i + 6][3]))] for i in range(6)] if len(HIST) >= 12 else [], "metrics")
p3 += demo("Cùng câu hỏi “tổng tiền của một lần đối soát”, giá trị biết và không biết lúc compile.",
           [("13e", f'Hằng số 752: tra EQ_ROWS của bước 752 → {E("13e", "Index Seek")}, seek + lookup {N("13e")} reads.'),
            ("13f", f'COMPARE_ID lấy từ header bằng JOIN: lúc compile chưa biết giá trị → ước theo density ≈ 5.794. Ngày 20260213 trỏ tới 752 nên plan seek vẫn ổn: {N("13f")} reads.'),
            ("13m", f'Cùng câu, ngày 20260212 trỏ tới 760 (500.000 dòng) nhưng vẫn plan seek + lookup cho ~5.794 dòng: {N("13m")} reads.'),
            ("13n", f'Biến cục bộ: 0,0833 × 620.004 ≈ 51.667 dòng cho mọi giá trị → scan {N("13n")} reads.'),
            ("13j", f'Service resolve COMPARE_ID trước rồi gửi số: ước đúng, {N("13j")} reads.')],
           "Giá trị có trong histogram chỉ giúp khi optimizer <i>thấy</i> giá trị đó. JOIN tới bảng cấu hình hay biến cục bộ che mất giá trị — resolve trước (như service) hoặc OPTION (RECOMPILE).",
           setup="DECLARE @amt DECIMAL(18,5);\nDECLARE @v BIGINT = 752;   -- dùng ở 13n",
           pairs=[("13f", "13m")])
p3 += h3("sniffing", "Parameter sniffing: plan của lần chạy đầu dùng cho mọi lần sau", "4:19:13")
p3 += ('<p>Sniffing tự nó là cơ chế có ích: lần compile đầu, optimizer nhìn giá trị thật của tham số để ước đúng số dòng thay vì đoán theo density. '
       'Vấn đề chỉ xuất hiện khi plan đó được <b>dùng lại</b> cho một giá trị có phân bố khác hẳn.</p>')
_sn = lambda l: {"reads": reads(l), "cpu": RES[l]["times"][0]["cpu_ms"], "elapsed": RES[l]["times"][0]["elapsed_ms"], "src": l}
p3 += sim("sniffing", "parameter sniffing", "Chọn giá trị lúc compile và giá trị của lần chạy: khi nào plan khớp dữ liệu, khi nào không?",
          {"values": [{"id": "752", "rows": 4, "plan": "seek"}, {"id": "760", "rows": 500000, "plan": "scan"}],
           "planName": {"seek": "Index Seek + Key Lookup", "scan": "Clustered Index Scan"},
           "cells": {"seek_752": _sn("13i"), "seek_760": _sn("13k"), "scan_760": _sn("13l"), "scan_752": _sn("13n")}})
p3 += demo("sp_executesql có parameter: chạy 752 trước (plan được cache), rồi 760; rồi 760 với RECOMPILE.",
           [("13i", 'Lần đầu @cid = 752 (4 dòng) → compile plan seek + lookup và lưu cache.'),
            ("13k", f'@cid = 760 dùng lại plan đó: 500.000 Key Lookup = {N("13k")} reads, {T("13k")} ms.'),
            ("13l", f'OPTION (RECOMPILE): plan riêng cho 760 (scan) {N("13l")} reads, {T("13l")} ms.')],
           "Dữ liệu lệch (4 vs 500.000 dòng) + plan cache = rủi ro sniffing. Sửa: RECOMPILE cho query hiếm mà lệch, <code>OPTIMIZE FOR</code>, hoặc tách đường cho giá trị lớn. Lab không dùng <code>DBCC FREEPROCCACHE</code> (server dùng chung) — comment NEWID tạo cache entry mới.",
           setup="""DECLARE @q NVARCHAR(MAX) = N'/* run <NEWID> */ SELECT @amt = SUM(ORG_TRANS_AMOUNT)
  FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = @cid OPTION (MAXDOP 1);';
DECLARE @amt DECIMAL(18,5);""",
           pairs=[("13k", "13l")])
p3 += ('<p><b>Parameter Sensitive Plan optimization</b> (PSP, SQL Server 2022, compat 160): với điều kiện bằng (=) trên cột phân bố lệch, SQL Server có thể giữ vài biến thể plan '
       'cho cùng một câu, theo khoảng số dòng ước tính. Lab chạy SQL Server 2022 ở compat 160 (plan ghi CE 160) nhưng plan 13k không có phần <code>Dispatcher</code>: PSP không tạo biến thể cho câu này, '
       'plan của 752 vẫn được dùng lại cho 760. Muốn biết PSP có áp dụng hay không, xem <code>Dispatcher</code> / <code>QueryVariantID</code> trong plan.</p>')
# ---- Hai chiều lệch ước lượng + memory grant (demo 18, 2026-12-14)
_q18 = """DECLARE @big DECIMAL(18,5) = 999999999999;   -- biến cục bộ: lúc compile không biết giá trị
SELECT @n = MAX(rn) FROM (
  SELECT ROW_NUMBER() OVER (ORDER BY ORG_FT, ORG_TRANS_AMOUNT) AS rn
  FROM recon.TRANSACTION_COMPARE_DETAIL WHERE ORG_TRANS_AMOUNT > @big) x
OPTION (MAXDOP 1);"""
SQL["18a1"] = SQL["18a2"] = _q18
SQL["18b"] = _q18.replace("OPTION (MAXDOP 1);", "OPTION (MAXDOP 1, RECOMPILE);")
_mg = lambda lab, k: RES[lab]["plans"][0].get(k)
_mb = lambda kb: vn(kb / 1024, 1)
_sem = dict(x.split("=") for x in RES["18s"]["text"][0].split())
_pool_mb = int(_sem["target_kb"]) / 1024
p3 += h3("uoc-lech", "Hai chiều lệch ước lượng và memory grant")
p3 += ('<p>Ước lượng sai có hai chiều, và hai chiều hỏng theo hai kiểu khác nhau. Ngoài việc chọn cách đọc (seek hay scan, join nào), '
       'số dòng ước còn quyết định <b>memory grant</b>: lượng bộ nhớ SQL Server cấp trước cho các toán tử cần chỗ làm việc như <b>Sort</b> và <b>Hash</b> (Hash Match, Hash Join).</p>'
       '<ul><li><b>Cấp một lần, trước khi chạy.</b> Grant ≈ số dòng ước × kích thước dòng ước. Query nhận đủ grant mới bắt đầu chạy.</li>'
       '<li><b>Giữ tới hết query.</b> Phần cấp thừa không được trả lại giữa chừng cho query khác dùng.</li>'
       '<li><b>Không xin thêm được.</b> Thiếu thì Sort/Hash ghi tạm xuống tempdb (<b>spill</b>) rồi đọc lại.</li>'
       '<li><b>Bộ nhớ cho grant có hạn</b> (resource semaphore; trên mini PC ' + vn(_pool_mb) + ' MB, demo 18s). '
       'Khi đã cấp hết, query mới — kể cả query nhỏ — phải xếp hàng, chờ với wait type <code>RESOURCE_SEMAPHORE</code>.</li></ul>'
       '<p>Vì vậy <b>ước quá cao</b> không làm chính query đó chậm, mà chiếm bộ nhớ của các query khác; '
       '<b>ước quá thấp</b> làm chính query đó chậm: plan lặp quá nhiều lần, hoặc spill xuống tempdb.</p>')
p3 += fig("fig-est-error", "Hai chiều lệch ước lượng trên dữ liệu đối soát: hậu quả với cách đọc, với memory grant, và ai chịu thiệt.")
p3 += demo("Cùng một Sort (ROW_NUMBER theo ORG_FT): ước quá cao rồi ước đúng; ước quá thấp rồi ước đúng. Xem memory grant cấp, dùng thật, và spill.",
           [("18a1", f'Biến cục bộ trong bất đẳng thức: optimizer đoán 30 % bảng = <b>{vn(OP("18a1", "Sort")["est_rows"])}</b> dòng, thực 0. '
                     f'Grant <b>{_mb(_mg("18a1", "memory_grant_kb"))} MB</b>, dùng {_mb(_mg("18a1", "memory_used_kb"))} MB.'),
            ("18b", f'OPTION (RECOMPILE): optimizer thấy giá trị @big, ước {vn(OP("18b", "Sort")["est_rows"])} dòng, grant {_mb(_mg("18b", "memory_grant_kb"))} MB. '
                    f'Thời gian gần như 18a1 ({T("18b")} so với {T("18a1")} ms): chênh lệch chỉ nằm ở bộ nhớ bị giữ.'),
            ("18c", f'@t không có statistics cột: ước <b>{vn(round(OP("18c", "Sort")["est_rows"]))}</b> dòng trạng thái 00, thực 580.201. '
                    f'Grant {_mb(_mg("18c", "memory_grant_kb"))} MB → Sort <b>spill</b> mức {_mg("18c", "spill_levels")}, {vn(_mg("18c", "spill_pages"))} page ghi xuống tempdb rồi đọc lại; {T("18c")} ms.'),
            ("18d", f'Cùng câu trên #t (có statistics): ước {vn(round(OP("18d", "Sort")["est_rows"]))}, grant {_mb(_mg("18d", "memory_grant_kb"))} MB, không spill; {T("18d")} ms.')],
           f'Ước quá cao: query đó vẫn nhanh, nhưng giữ {_mb(_mg("18a1", "memory_grant_kb"))} MB trong khi chỉ cần ~{_mb(_mg("18b", "memory_grant_kb"))} MB. '
           f'Với {vn(_pool_mb)} MB cho grant, khoảng {vn(_pool_mb * 1024 / _mg("18a1", "memory_grant_kb"))} query như 18a1 chạy cùng lúc là hết chỗ; query thứ tiếp theo phải chờ. '
           'Ước quá thấp: chính query đó trả giá bằng spill. Sửa cả hai bằng cách cho optimizer thấy giá trị và số dòng thật.',
           setup="DECLARE @n BIGINT;",
           pairs=[("18a1", "18b"), ("18c", "18d")],
           mech=('<p>Xem trong actual plan: thuộc tính <code>MemoryGrantInfo</code> của node gốc (<code>GrantedMemory</code>, <code>MaxUsedMemory</code>) '
                 'và cảnh báo vàng trên Sort/Hash (<code>SpillToTempDb</code>, kèm số page ghi tempdb). Grant lớn gấp nhiều lần MaxUsed là dấu hiệu ước quá cao; '
                 'cảnh báo spill là dấu hiệu ước quá thấp.</p>'))
p3 += table(["Demo", "Dòng ước → thực (Sort)", "Grant cấp", "Dùng thật", "Spill", "Elapsed"], [
    [l, f'{vn(round(OP(l, "Sort")["est_rows"]))} → {vn(OP(l, "Sort")["actual_rows"])}', f'{_mb(_mg(l, "memory_grant_kb"))} MB', f'{_mb(_mg(l, "memory_used_kb"))} MB',
     (f'{vn(_mg(l, "spill_pages"))} page' if _mg(l, "spill_pages") else "–"), f'{T(l)} ms']
    for l in ("18a1", "18a2", "18b", "18c", "18d")])
p3 += (f'<p><b>18a2</b> là 18a1 chạy lại đúng text, dùng plan trong cache: plan ghi <code>IsMemoryGrantFeedbackAdjusted = Yes: Adjusting</code> và grant giảm từ '
       f'{_mb(_mg("18a1", "memory_grant_kb"))} xuống {_mb(_mg("18a2", "memory_grant_kb"))} MB. Đó là <b>memory grant feedback</b> (row mode từ SQL Server 2019, compat 150): SQL Server ghi nhớ lượng bộ nhớ đã dùng '
       'và chỉnh grant cho lần sau. Nó giúp nhưng không thay được ước lượng đúng: lần chạy đầu vẫn cấp thừa, plan biên dịch lại thì mất phần đã học, '
       'và query có tham số dao động (lúc nhiều lúc ít dòng) làm feedback tự tắt.</p>'
       f'<p><b>18d</b> ước đúng số dòng nhưng vẫn cấp {_mb(_mg("18d", "memory_grant_kb"))} MB, dùng {_mb(_mg("18d", "memory_used_kb"))} MB: grant còn nhân với <b>kích thước dòng ước</b>, '
       'và cột <code>VARCHAR(n)</code> được ước bằng nửa độ dài khai báo. Khai báo cột rộng quá mức cần (VARCHAR(4000), NVARCHAR(MAX)) cũng làm grant phình.</p>')
p3 += table(["", "Ước > thực (đánh giá quá cao)", "Ước < thực (đánh giá quá thấp)"], [
    ["Ví dụ trong lab", "13n biến cục bộ (51.667 / 4); 13f giá trị qua JOIN (5.794 / 4); 18a1 (186.001 / 0)",
     "13k, 14r sniffing (4 / 500.000); 13m (5.794 / 500.000); 17f @t (787 / 580.201); 18c"],
    ["Cách đọc bị chọn", "scan cả bảng, Hash/Merge Join cho vài dòng", "seek + Key Lookup, Nested Loops lặp hàng trăm nghìn lần"],
    ["Memory grant", "cấp thừa, giữ suốt query", "cấp thiếu → Sort/Hash spill xuống tempdb"],
    ["Ai chịu thiệt", "các query khác: chờ <code>RESOURCE_SEMAPHORE</code>, bộ nhớ cho buffer pool bị thu hẹp", "chính query đó: reads, CPU, thời gian tăng"],
    ["Dấu hiệu trong plan", "Estimated rows ≫ Actual rows; GrantedMemory ≫ MaxUsedMemory", "Estimated rows ≪ Actual rows; cảnh báo spill trên Sort/Hash"],
    ["Cách sửa", "RECOMPILE / tham số thay biến cục bộ, viết điều kiện SARGable, statistics đúng", "RECOMPILE hoặc tách plan theo giá trị, #temp thay @table, cập nhật statistics"]])
p3 += ('<div class="source"><b>Tài liệu chính thống</b>: '
       '<a href="https://learn.microsoft.com/en-us/sql/relational-databases/performance/intelligent-query-processing-memory-grant-feedback" target="_blank" rel="noopener">Memory grant feedback</a> '
       '(grant thừa ảnh hưởng tính đồng thời, grant thiếu gây spill tốn kém); '
       '<a href="https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-exec-query-memory-grants-transact-sql" target="_blank" rel="noopener">sys.dm_exec_query_memory_grants</a> '
       '(query chờ grant có wait <code>RESOURCE_SEMAPHORE</code>); '
       '<a href="https://learn.microsoft.com/en-us/sql/relational-databases/system-dynamic-management-views/sys-dm-exec-query-resource-semaphores-transact-sql" target="_blank" rel="noopener">sys.dm_exec_query_resource_semaphores</a>; '
       '<a href="https://learn.microsoft.com/en-us/sql/relational-databases/event-classes/sort-warnings-event-class" target="_blank" rel="noopener">Sort Warnings</a> (sort không vừa bộ nhớ, ghi tạm xuống đĩa).</div>')
p3 += quiz([("Ước quá cao thì query đó có chậm không? Vậy vì sao vẫn là lỗi?",
             f"Thường không: 18a1 và 18b cùng ~{T('18b')} ms. Nhưng 18a1 giữ {_mb(_mg('18a1', 'memory_grant_kb'))} MB suốt thời gian chạy; nhiều query như vậy cùng lúc là hết bộ nhớ cho grant, query khác phải chờ RESOURCE_SEMAPHORE."),
            ("Query đã chạy xong mà chỉ dùng 1 MB, phần thừa có được trả lại sớm không?",
             "Không trong lúc query đang chạy: grant được cấp trọn từ đầu và giữ tới khi query xong. Đó là lý do grant thừa chặn query khác."),
            ("Thấy cảnh báo spill trên Sort, nghi chiều ước nào?",
             "Ước quá thấp: grant tính theo số dòng ước nên không đủ cho số dòng thật (18c: ước 787, thực 580.201).")])
p3 += h3("auto-update", "Khi nào statistics tự cập nhật — và một bất ngờ", extra=True)
p3 += (f'<p>Từ SQL Server 2016 (compat 130), ngưỡng tự cập nhật = MIN(500 + 20 %·n, √(1000·n)) = <b>24.899</b> thay đổi với n = 620.004 (13g). '
       f'Thử UPDATE 25.000 dòng trong transaction rồi <b>ROLLBACK</b>: dữ liệu không đổi nhưng <code>modification_counter</code> vẫn lên 25.000. Lần compile kế tiếp (13v) thấy vượt ngưỡng → tự cập nhật stats '
       f'<b>lấy mẫu</b> ({vn(int(STAT_V[0][2])) if STAT_V else "48.106"} dòng) → histogram còn {STAT_V[0][3] if STAT_V else "11"} bước, mất bước 752 → ước tính 752 thành ~787 dòng thay vì 4. '
       f'<code>UPDATE STATISTICS … WITH FULLSCAN</code> (13w) trả lại ước tính 4. Stats tự tạo trên ORG_TRANS_DATE: lấy mẫu {vn(int(STAT_U[0][2]))} dòng, {STAT_U[0][3]} bước; FULLSCAN {STAT_U[1][3]} bước (13u) — số dòng mẫu và số bước đổi theo mỗi lần lấy mẫu.</p>')
p3 += demo("Recompile cùng câu COMPARE_ID = 752 sau ROLLBACK, rồi sau FULLSCAN.",
           [("13v", f'Vượt ngưỡng → tự cập nhật stats lấy mẫu trước khi ước tính; bước 752 mất khỏi histogram → {E("13v", "Index Seek")}.'),
            ("13w", f'Sau UPDATE STATISTICS … WITH FULLSCAN: {E("13w", "Index Seek")}.')],
           "Sau đợt ghi lớn (kể cả bị rollback), kiểm lại stats của cột lệch; FULLSCAN cho cột có giá trị hiếm quan trọng.",
           setup="DECLARE @amt DECIMAL(18,5);", pairs=[("13v", "13w")])
p3 += callout("warn", "Hiểu lầm thường gặp", "<p>“ROLLBACK thì như chưa có gì.” — Dữ liệu thì đúng, nhưng bộ đếm thay đổi của stats vẫn tăng. Batch lỗi rollback liên tục có thể làm stats bị cập nhật lấy mẫu vào lúc không ngờ.</p>")
p3 += quiz([("Vì sao biến cục bộ cho ước tính 51.667 dòng?", "Giá trị biến không biết lúc compile nên optimizer dùng density: 620.004 × 1/12."),
            ("Có 12 lần đối soát; một lần có 4 dòng, một lần 500.000. Plan cache gây vấn đề gì?", f"Plan compile cho lần đầu được dùng cho mọi tham số: plan 4 dòng cho 500.000 dòng → {N('13k')} reads."),
            ("FULLSCAN có luôn cho nhiều bước histogram hơn không?", f"Không: 13u FULLSCAN {STAT_U[1][3]} bước, lấy mẫu {STAT_U[0][3]} bước. Số bước do thuật toán gộp bước; FULLSCAN đúng hơn về số dòng mỗi bước.")])

p3 += h2("procedure-udf", "Stored procedure, UDF và ngữ cảnh thực thi", "4:47:00,5:21:21,5:31:22,5:45:02")
p3 += ('<p><b>Stored procedure</b> được compile một lần và cache — cùng cơ chế sniffing như trên. <b>Scalar UDF</b> (hàm trả một giá trị) trong SELECT/WHERE về logic chạy cho từng dòng; '
       'từ SQL Server 2019, hàm đủ điều kiện được <b>inline</b> (nhúng thân hàm vào plan). <b>Inline TVF</b> (hàm trả bảng một câu SELECT) luôn được nhúng như view có tham số.</p>')
p3 += fig("fig-proc-udf", "Đổi chuỗi dd/MM/yyyy sang ngày trên 616.603 dòng VPB: UDF inline, không inline, biểu thức thẳng, so chuỗi.")
p3 += demo("Procedure tính tổng tiền theo lần đối soát (752 rồi 760); scalar UDF đổi chuỗi dd/MM/yyyy sang ngày trên 616.603 dòng VPB; inline TVF.",
           [("14q", f'Lần đầu 752: plan seek + lookup, {N("14q")} reads.'),
            ("14r", f'760 dùng lại plan của 752: {N("14r")} reads, {T("14r")} ms.'),
            ("14s", f'WITH RECOMPILE: plan riêng, {N("14s")} reads.'),
            ("14a", f'UDF được inline (inline_type = 1): thân hàm nhúng vào plan, {T("14a")} ms.'),
            ("14b", f'Cùng hàm WITH INLINE = OFF: 616.603 lời gọi riêng, không chạy parallel được, {T("14b")} ms (CPU {T("14b", "cpu_ms")} ms).'),
            ("14c", f'Biểu thức thẳng TRY_CONVERT: {T("14c")} ms.'),
            ("14f", f'So chuỗi đúng định dạng, không đổi kiểu: {T("14f")} ms.'),
            ("14d", f'Inline TVF tóm tắt lần 779: được nhúng như view có tham số, {N("14d")} reads.'),
            ("14e", f'TVF + CROSS APPLY cho mọi header: {N("14e")} reads — plan như viết tay.')],
           "Ưu tiên biểu thức thẳng hoặc inline TVF; kiểm <code>sys.sql_modules.inline_type</code> nếu dùng scalar UDF. Procedure không miễn nhiễm sniffing.",
           setup="""CREATE PROCEDURE lab.usp_compare_amount @compareId BIGINT, @total DECIMAL(18,5) OUTPUT AS
  SELECT @total = SUM(ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = @compareId;
CREATE FUNCTION lab.fn_ddmmyyyy (@s VARCHAR(10)) RETURNS DATE
  AS BEGIN RETURN TRY_CONVERT(DATE, @s, 103); END;          -- bản _noinline: thêm WITH INLINE = OFF
CREATE FUNCTION lab.tvf_compare_summary (@compareId BIGINT) RETURNS TABLE AS RETURN
  SELECT RECONCILIATION_STATUS, COUNT(*) AS n, SUM(ORG_TRANS_AMOUNT) AS amount
  FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = @compareId GROUP BY RECONCILIATION_STATUS;
DECLARE @t DECIMAL(18,5);""",
           pairs=[("14r", "14s"), ("14a", "14b")], show=3)
p3 += (f'<p>14a, 14b, 14c, 14f đều <b>{N("14a")} logical reads</b> — đọc cùng một lượng page — nhưng elapsed từ {T("14f")} tới {T("14b")} ms. '
       'Query có thể chậm vì đọc nhiều (I/O), vì tính nhiều (CPU — như UDF không inline), hoặc vì chờ (lock, I/O, memory grant — khi đó elapsed cao mà CPU và reads thấp). '
       'Logical reads không đổi chưa có nghĩa là không còn gì để tối ưu.</p>')
p3 += quiz([("Vì sao 14b chậm gấp >10 lần 14a dù cùng logic?", "Không inline: mỗi dòng là một lời gọi hàm riêng (ngữ cảnh thực thi riêng), chặn parallelism và optimizer không thấy bên trong."),
            ("Inline TVF khác scalar UDF ở plan thế nào?", "Thân inline TVF được nhúng vào plan ngoài như view — optimizer chọn index/join cho nó.")])

p3 += h2("temp-table-var", "Temp table và table variable: lưu trữ và truy xuất")
_t17 = lambda lab, key: next(x.split("=", 1)[1] for x in RES[lab]["text"] if x.startswith(key + "="))
_o17 = {x.split()[0].split("=")[1]: dict(t.split("=") for t in x.split()[1:]) for x in RES["17o"]["text"]}
_v17 = next(k for k in _o17 if k != "#t")
p3 += ('<p>Hai cách giữ dữ liệu tạm trong T-SQL: <code>CREATE TABLE #t</code> (temp table) và <code>DECLARE @t TABLE</code> (table variable). '
       'Hiểu lầm phổ biến: “@table nằm trong RAM, #temp nằm trên đĩa”. Demo 17 nạp cùng 620.004 dòng (DETAIL_ID, COMPARE_ID, RECONCILIATION_STATUS, ORG_TRANS_AMOUNT) vào cả hai, cùng khoá chính DETAIL_ID, rồi đo.</p>')
p3 += predict("@t và #t, cái nào được lưu trong tempdb?",
              f'<p><b>Cả hai.</b> Nạp 620.004 dòng cấp phát {vn(int(_t17("17a", "tempdb_pages")))} page tempdb cho #t và {vn(int(_t17("17b", "tempdb_pages")))} page cho @t; '
              f'@t xuất hiện trong <code>tempdb.sys.tables</code> dưới tên hệ thống sinh <code>{_v17}</code>.</p>')
p3 += fig("fig-temp-var", "Kết quả demo 17: giống nhau về nơi lưu; khác ở statistics, ước số dòng, plan và transaction.")
p3 += demo("So #t và @t trên cùng dữ liệu: nạp, lọc trạng thái hiếm (01, 3.401 dòng) và trạng thái chiếm 94 % (00, 580.201 dòng) rồi join lại bảng chi tiết.",
           [("17a", f'INSERT vào #t: {T("17a")} ms; <code>sys.dm_db_task_space_usage</code> ghi nhận {vn(int(_t17("17a", "tempdb_pages")))} page cấp phát trong tempdb.'),
            ("17b", f'INSERT vào @t: {T("17b")} ms, {vn(int(_t17("17b", "tempdb_pages")))} page tempdb — cùng chỗ lưu với #t.'),
            ("17c", f'#t, STATUS = \'01\': auto stats cho ước {vn(round(OP("17c", "Nested Loops")["est_rows"]))} dòng / thực 3.401 → Nested Loops + seek, {N("17c", "TRANSACTION_COMPARE_DETAIL")} reads trên bảng chi tiết.'),
            ("17d", f'@t, cùng câu: ước <b>{vn(round(OP("17d", "Nested Loops")["est_rows"]))}</b> dòng (không có statistics cột, SQL Server đoán ≈ √620.004) — vẫn ra Nested Loops; ở đây đoán sai không hại vì thật sự ít dòng.'),
            ("17e", f'#t, STATUS = \'00\': ước {vn(round(OP("17e", "Merge Join")["est_rows"]))} / thực 580.201 → <b>Merge Join</b> hai scan theo DETAIL_ID, {N("17e", "TRANSACTION_COMPARE_DETAIL")} reads, {T("17e")} ms.'),
            ("17f", f'@t, STATUS = \'00\': vẫn ước <b>{vn(round(OP("17f", "Nested Loops")["est_rows"]))}</b> dòng → Nested Loops 580.201 lần seek, <b>{N("17f", "TRANSACTION_COMPARE_DETAIL")}</b> reads, {T("17f")} ms.')],
           f'Nơi lưu giống nhau: cả hai là bảng thật trong tempdb, page đi qua buffer pool như mọi bảng khác. Khác nhau nằm ở <b>truy xuất</b>: '
           f'#t có statistics (tempdb.sys.stats: {_o17["#t"]["stats"]}, trong đó {_o17["#t"]["auto_stats"]} tự tạo khi lọc), @t chỉ có index khai báo ({_o17[_v17]["stats"]}, không tự tạo stats cột) '
           'nên mọi điều kiện lọc trên @t là đoán. Từ SQL Server 2019 (compat 150+) optimizer biết <i>tổng số dòng</i> của @t lúc compile (deferred compilation), '
           'nhưng vẫn không biết phân bố giá trị — 17f đọc gấp ~60 lần 17e vì vậy. Dùng @t cho tập nhỏ (vài trăm dòng) hoặc khi chỉ duyệt hết không lọc; dữ liệu lớn hoặc cần lọc/join thì dùng #t.',
           setup="CREATE TABLE #t (DETAIL_ID BIGINT PRIMARY KEY, COMPARE_ID BIGINT,\n  RECONCILIATION_STATUS VARCHAR(10), ORG_TRANS_AMOUNT DECIMAL(18,5));\n"
                 "DECLARE @t TABLE (DETAIL_ID BIGINT PRIMARY KEY, COMPARE_ID BIGINT,\n  RECONCILIATION_STATUS VARCHAR(10), ORG_TRANS_AMOUNT DECIMAL(18,5));",
           pairs=[("17a", "17b"), ("17c", "17d"), ("17e", "17f")], show=3)
p3 += '<div class="source"><b>Tài liệu chính thống</b>: <a href="https://learn.microsoft.com/en-us/sql/t-sql/data-types/table-transact-sql" target="_blank" rel="noopener">table (Transact-SQL)</a> — table variable không phải cấu trúc chỉ nằm trong bộ nhớ; không giữ statistics; transaction rollback không ảnh hưởng tới nó; tự dọn khi hết batch, procedure hoặc function; không tạo index riêng sau khi khai báo được (chỉ khai báo inline). <a href="https://learn.microsoft.com/en-us/sql/relational-databases/performance/intelligent-query-processing-details#table-variable-deferred-compilation" target="_blank" rel="noopener">Table variable deferred compilation</a> — từ SQL Server 2019 (compat 150), optimizer dùng số dòng thật của table variable thay cho mức đoán 1 dòng, nhưng không thêm column statistics (đúng với ước 787 ở 17d/17f). <a href="https://learn.microsoft.com/en-us/sql/relational-databases/databases/tempdb-database" target="_blank" rel="noopener">tempdb database</a> — tempdb chứa temp table, table variable và worktable của spool.</div>'
p3 += table(["", "#temp table (<code>#t</code>)", "table variable (<code>@t</code>)", "Bằng chứng trong lab"], [
    ["Nơi lưu", "tempdb", "tempdb", f"17a/17b: {_t17('17a', 'tempdb_pages')} / {_t17('17b', 'tempdb_pages')} page; tên <code>{_v17}</code> trong tempdb.sys.tables"],
    ["Statistics cột", "có, tự tạo khi cần", "không (chỉ index khai báo)", f"17o: stats {_o17['#t']['stats']} / {_o17[_v17]['stats']}"],
    ["Ước số dòng khi lọc", "theo histogram", "đoán", f"17f: ước {E('17f', 'Nested Loops')} / thực 580.201"],
    ["Index sau khi tạo", "<code>CREATE INDEX</code> lúc nào cũng được", "chỉ khai báo inline trong <code>DECLARE</code>", "—"],
    ["Transaction", "ROLLBACK hoàn tác", "ROLLBACK <b>không</b> hoàn tác", f"17r: {vn(int(_t17('17r', 'temp_rows_after_rollback')))} / {vn(int(_t17('17r', 'var_rows_after_rollback')))} dòng"],
    ["Phạm vi", "session; proc tạo ra thì tới hết proc", "batch / proc / function khai báo nó", "—"],
    ["Recompile", "có thể recompile khi dữ liệu đổi nhiều", "ít recompile hơn", "—"]])
p3 += quiz([("@table variable có nằm hoàn toàn trong RAM không?", f"Không. Nó là bảng trong tempdb như #temp (17b cấp phát {_t17('17b', 'tempdb_pages')} page tempdb); page nóng thì nằm trong buffer pool, với cả hai loại như nhau."),
            ("Vì sao 17f đọc 1,7 triệu page còn 17e chỉ ~29 nghìn?", "@t không có statistics cột nên optimizer đoán 787 dòng cho STATUS = '00' và chọn Nested Loops; thực tế 580.201 dòng = 580.201 lần seek. #t có histogram nên chọn Merge Join."),
            ("Giữ log lỗi qua ROLLBACK thì dùng loại nào?", "@table: dữ liệu trong table variable không bị ROLLBACK hoàn tác (17r), nên có thể ghi lỗi vào @t rồi ghi ra bảng thật sau khi rollback.")])

p3 += h2("checklist", "Quy trình chẩn đoán và tối ưu truy vấn", "5:58:00")
p3 += ('<p>Khi một query chậm, đi theo cây dưới: đo trước, phân loại theo con số nổi bật nhất (đọc nhiều hay tính nhiều), '
       'kiểm ước/thực và waits, rồi chỉ sửa <b>một</b> yếu tố mỗi lần và đo lại. Elapsed cao mà CPU và reads đều thấp thì đi thẳng sang waits: query đang chờ, không phải chuyện index. '
       'Mỗi nhánh có một demo trong bài làm ví dụ đo được.</p>')
p3 += fig("fig-tuning-flow", "Cây quyết định khi query chậm; số dưới mỗi mục là demo tương ứng trong bài.")
p3 += ('<p>Bảng tra chi tiết: triệu chứng thấy trong plan, cách sửa, và số đo trước/sau trong lab.</p>')
p3 += fig("fig-checklist", "Triệu chứng → cách sửa → số đo trước/sau trên dữ liệu đối soát.")
p3 += ('<ol><li><b>Đo trước khi sửa</b>: <code>SET STATISTICS IO, TIME ON</code> + actual plan. So logical reads, không chỉ thời gian.</li>'
       '<li><b>Elapsed cao nhưng CPU và reads thấp</b>: query đang chờ — xem waits và blocking (<code>sys.dm_exec_session_wait_stats</code>, <code>sys.dm_exec_requests</code>) trước khi đụng index.</li>'
       '<li><b>Ước / thực lệch &gt; 10 lần</b> ở một toán tử: tìm nguồn (biến cục bộ, JOIN che giá trị, stats lấy mẫu/cũ, sniffing) trước khi thêm index.</li>'
       '<li><b>Scan trên cột đang lọc</b>: index có cột đó đứng đầu chưa? composite đúng thứ tự (= trước, range/ORDER BY sau)?</li>'
       '<li><b>Key/RID Lookup chiếm % lớn</b>: INCLUDE cột thiếu hoặc bớt cột SELECT; số dòng có vượt tipping point (≈1 % bảng trong lab này, không phải ngưỡng chung)?</li>'
       '<li><b>Hàm / CONVERT_IMPLICIT trên cột</b>: viết lại range nửa mở; đúng kiểu tham số (JDBC NVARCHAR).</li>'
       '<li><b>LIKE \'%…%\'</b> trên văn bản: nếu nghiệp vụ là tìm theo từ thì full-text (khác ngữ nghĩa với LIKE).</li>'
       '<li><b>TOP + ORDER BY scan xa</b>: row goal — index khớp cả WHERE và ORDER BY, hoặc keyset pagination.</li>'
       '<li><b>Toán tử chạy hàng nghìn lần / Spool</b>: CTE, JOIN, window function.</li>'
       '<li><b>Scalar UDF trong WHERE/SELECT</b>: biểu thức thẳng hoặc inline TVF.</li>'
       f'<li><b>Index mới có giá</b>: 5 index làm INSERT 100.000 dòng tốn CPU ~{_ratio(W2[0], W1[0])} lần, elapsed ~{_ratio(W2[1], W1[1])} lần (05w). Gợi ý missing index chỉ là gợi ý.</li></ol>')
p3 += quiz([("Thấy elapsed giảm sau khi sửa nhưng logical reads không đổi, kết luận được gì?", "Chưa đủ để kết luận: elapsed dao động theo cache nóng và tải máy, nên chạy lại vài lần và so CPU time. Nhưng reads không đổi cũng không có nghĩa là không tối ưu được — 14a và 14b cùng reads mà CPU khác hơn 10 lần."),
            ("Bước đầu tiên khi một query chậm đột ngột dù không đổi code?", "Xem actual plan: so ước/thực; kiểm stats vừa cập nhật (lấy mẫu?) hoặc plan cache đang dùng plan của tham số khác.")])


def official_url(path):
    if path.startswith('https://'):
        return path
    if path.startswith('../t-sql/'):
        return 'https://learn.microsoft.com/en-us/sql/t-sql/' + path.removeprefix('../t-sql/')
    return 'https://learn.microsoft.com/en-us/sql/relational-databases/' + path


def _ref_url(p):
    u = official_url(p)
    if '/azure/' in u:
        return u
    base, _, frag = u.partition('#')
    return base + '?view=sql-server-ver16' + ('#' + frag if frag else '')


rows = [[f'<a href="{_ref_url(p)}" target="_blank" rel="noopener">{n}</a>', s, w] for n, p, s, w in official]
p3 += h2("tai-lieu-tham-khao", "Tài liệu tham khảo và phạm vi dẫn chứng", extra=True)
p3 += ('<p>Tài liệu Microsoft xác nhận <i>cơ chế</i>; chúng không xác nhận các con số của lab. Số page, reads, CPU, ước/thực lấy từ <code>lab/results/*.json</code> và <code>lab/out/*.out</code> '
       'của lần chạy trên bản sao dữ liệu đối soát; chạy lại bằng <code>cd tools/sqlplan-viewer/lesson/lab &amp;&amp; ./run_demo.sh all</code> (xem <code>lab/README.md</code>).</p>')
p3 += fig("fig-evidence", "Hai nguồn có vai trò riêng.") + table(["Tài liệu chính thống", "Dẫn chứng cho", "Trong bài"], rows)
page("lesson-query-tuning-3-stats.html", 3, "Statistics, đơn vị thực thi và quy trình tuning",
     "Histogram và density quyết định estimated rows; plan cache, parameter sniffing và ngưỡng tự cập nhật stats; procedure, scalar UDF, inline TVF; cuối cùng là checklist tuning có số đo trước/sau.",
     p3)

# =============================================================== MỤC LỤC
flow = [("0", "lesson-query-tuning-0-nen.html", [("cau-hoi-mo-dau", "Vấn đề mở đầu: 3 page hay 27.029 page"), ("hanh-trinh", "Kiến trúc xử lý truy vấn"),
         ("buffer-pool", "Bộ nhớ đệm: page, buffer pool, logical/physical reads"), ("khong-cache-ket-qua", "Cơ chế cache: page và plan, không có result cache"), ("chi-so-do", "Các chỉ số đo hiệu năng")]),
        ("1", "lesson-query-tuning-1-index.html", [("page-8kb", "Cấu trúc data page 8 KB: slot array, ghost, compaction"), ("extent-iam", "Cấp phát không gian: extent và IAM"),
         ("b-tree", "Cấu trúc B+ tree của index (3 tầng thật)"), ("clustered-seek-scan", "Clustered index: seek và scan"),
         ("non-clustered-key-lookup", "Non-clustered index, Key Lookup, tipping point"), ("include-covering", "Covering index và INCLUDE"), ("heap-rid", "Heap và RID Lookup"),
         ("do-chon-loc", "Độ chọn lọc và chi phí ghi của index"), ("bay-select-star", "Ảnh hưởng của SELECT *"), ("composite", "Composite index và thứ tự cột khoá")]),
        ("2", "lesson-query-tuning-2-plan.html", [("plan-don-gian", "Cấu trúc một execution plan"), ("optimizer-cardinality", "Ước lượng cardinality và lựa chọn plan"),
         ("sargability", "SARGability của điều kiện lọc"), ("doc-plan", "Phân tích plan của truy vấn thực tế"), ("join-vat-ly", "Thuật toán join vật lý"),
         ("aggregate", "Thuật toán gom nhóm"), ("correlated-cte", "Subquery tương quan và khử tương quan"), ("cte-tai-cao", "Chi phí thực thi của CTE"),
         ("row-goal-napas", "Tình huống: row goal khi phân trang NAPAS")]),
        ("3", "lesson-query-tuning-3-stats.html", [("statistics", "Statistics, parameter sniffing, ngưỡng tự cập nhật"), ("uoc-lech", "Hai chiều lệch ước lượng và memory grant"), ("procedure-udf", "Stored procedure, UDF, ngữ cảnh thực thi"),
         ("temp-table-var", "Temp table và table variable"), ("checklist", "Quy trình chẩn đoán và tối ưu")])]
toc = ('<h2 id="cach-doc" data-extra>Cách đọc</h2><p>Bài mở bằng <b>Phần 0</b>: một câu SQL đi qua những khối nào và đọc các con số đo ra sao. Sau đó đi <b>từ nền lên</b>: một page 8 KB → extent → B-tree → các loại index và cách đọc chúng → optimizer chọn cách đọc nào → statistics khiến nó chọn đúng hay sai. '
       'Mỗi mục chỉ dùng thuật ngữ đã giải thích trước đó. Mỗi demo theo khuôn <b>mục tiêu → câu lệnh → plan → số đo → cơ chế → bài học</b>; '
       'phần kiến thức mở rộng gắn nhãn <b>bổ sung</b>. Mọi kết luận theo số đo thật trên mini PC. Câu SQL trong bài là dạng đọc cho dễ; script trong <code>lab/</code> gán kết quả vào biến (<code>SELECT @a = …</code>) để không tính thời gian trả dòng về client, plan như nhau. Mỗi phần mở đầu bằng một câu hỏi để <b>đoán trước</b> rồi mới xem kết quả; B-tree, tipping point và parameter sniffing có <b>mô phỏng</b> kéo thả dùng số đo thật. Cuối mỗi mục có câu hỏi tự kiểm tra (bấm để xem đáp án).</p>'
       + fig("fig-journey", "Bản đồ của cả bài: mỗi phần học một khối."))
toc += ('<h2 id="lo-trinh" data-extra>Lộ trình: phần lõi và phần nâng cao</h2>'
        '<p>Bài có hai tầng. <b>Phần lõi</b> đủ để đọc plan, nhận ra các lỗi index và plan hay gặp, và biết cách đo — khoảng <b>1 giờ đọc</b> '
        '(chưa tính thời gian xem plan và chạy lại lab). <b>Phần nâng cao</b> (bản đồ byte của page, extent/IAM, heap/RID, thuật toán gom nhóm, '
        'khử tương quan, row goal, ngưỡng cập nhật statistics, temp table và table variable…) đặt trong khung thu gọn có nhãn <b>Nâng cao</b>; '
        'trong mỗi demo, các biến thể phụ nằm ở “Xem thêm biến thể”. Đọc lần đầu: bỏ qua mọi khung thu gọn; lần hai mới mở ra.</p>')
_lv = '<div class="path"><p class="step">Đọc nhanh — chỉ phần lõi</p><ol>'
for part, href, items in flow:
    core = [(i, t) for i, t in items if i not in ADV_H2]
    _lv += f'<li><b>Phần {part}</b>: ' + ' · '.join(f'<a href="{href}#{i}">{t}</a>' for i, t in core) + '</li>'
toc += _lv + '</ol></div>'
toc += '<h2 id="mach-bai" data-extra>Mạch bài</h2>'
for part, href, items in flow:
    toc += (f'<h3>Phần {part}. {dict(NAV)[href].split(". ", 1)[1]}</h3><ol>'
            + ''.join(f'<li><a href="{href}#{i}">{t}</a>{" <i>· nâng cao</i>" if i in ADV_H2 else ""}</li>' for i, t in items) + '</ol>')
toc += '<h2 id="du-lieu" data-extra>Dữ liệu dùng trong bài</h2><p>Bản sao (<code>SELECT … INTO</code>, chỉ đọc từ DB gốc) của DB đối soát vào <code>TUNING_LAB.recon</code>, tái tạo đúng index gốc:</p>'
toc += table(["Bảng", "Dòng", "Vai trò trong bài"],
             [["TRANSACTION_COMPARE_DETAIL", "620.004", "bảng chính: chi tiết đối soát (Phần 1–3)"],
              ["TRANSACTION_VPB_DETAIL / _MERCHANT_DETAIL", "616.603 / 616.603", "hai phía nguồn: join, UDF ngày dd/MM/yyyy"],
              ["NAPAS_TRANSACTION_COMPARE_DETAIL", "2.963.123", "bảng lớn: độ sâu cây, row goal khi phân trang"],
              ["TRANSACTION_COMPARE / _VPB / _MERCHANT", "107 header", "header lần đối soát: JOIN che giá trị, tổng đã tính sẵn"]])
toc += ('<p><b>Compatibility level</b> (“compat”) là mức hành vi của database, thường gắn với phiên bản ra mắt nó. Lab chạy <b>SQL Server 2022, compat 160</b>; '
        'vài demo ép optimizer đời cũ bằng <code>USE HINT (\'QUERY_OPTIMIZER_COMPATIBILITY_LEVEL_150\')</code> để so sánh.</p>')
toc += table(["Compat level", "100", "110", "120", "130", "140", "150", "160"],
             [["Phiên bản SQL Server", "2008 / 2008 R2", "2012", "2014", "2016", "2017", "2019", "2022"]])
toc += '<p>Không có giá trị nghiệp vụ từng dòng trong bài: output lab che mã dài (<code>FT26…***</code>), chỉ in số đếm, key kỹ thuật (DETAIL_ID) và plan.</p>'
toc += '<h2 id="thuat-ngu" data-extra>Thuật ngữ (dùng thống nhất trong bài)</h2>'
toc += table(["Dùng trong bài", "Tiếng Anh / tên trong plan", "Nghĩa ngắn"],
             [["page", "page", "đơn vị đọc/ghi 8 KB"], ["slot array", "slot array / row offset array", "mảng offset 2 byte ở cuối page, giữ thứ tự key"],
              ["ghost record", "ghost record", "dòng đã DELETE, chờ dọn nền"], ["extent", "extent", "8 page liền nhau, đơn vị cấp phát"],
              ["leaf level / tầng trên", "leaf level / intermediate, root", "tầng chứa dòng (hoặc index key) / non-leaf level"],
              ["seek / scan", "Index Seek / Index Scan", "đi theo cây / đọc mọi page lá"], ["Key Lookup / RID Lookup", "Key Lookup / RID Lookup", "quay về bảng lấy cột thiếu"],
              ["covering", "covering index", "index chứa đủ cột của query"], ["selectivity", "selectivity", "tỉ lệ dòng điều kiện giữ lại"],
              ["estimated rows", "cardinality estimate", "optimizer đoán bao nhiêu dòng qua toán tử"], ["row goal", "row goal", "tối ưu để ra N dòng đầu (TOP, EXISTS)"],
              ["SARGable", "search argument", "điều kiện dùng được thứ tự index"], ["statistics", "statistics: histogram + density", "phân bố giá trị cột"],
              ["parameter sniffing", "parameter sniffing", "plan compile theo tham số đầu tiên"]], "gloss")
toc += '<h2 id="slide" data-extra>Dùng cho slide</h2><p><a href="slides/deck.html">Deck seminar 43 slide</a> (HTML, phím ← →, M mục lục, N ghi chú, A hiện đáp án, F toàn màn hình), số đo lấy từ cùng lab với bài giảng. Mỗi mục có một hình chính tái dùng được (<code>assets/fig-*.svg</code>, plan <code>assets/plan-*.svg</code>); vẽ lại bằng <code>lab/concepts.py</code>, <code>lab/plan2svg.py --all</code>, <code>lab/charts.py</code>.</p>'
page("lesson-query-tuning.html", None, "Tối ưu truy vấn SQL Server: từ cấu trúc lưu trữ tới execution plan",
     "Bài giảng tuning query SQL Server, mọi demo chạy thật trên bản sao dữ liệu đối soát (reconciliation) — đi từ cấu trúc page lên index, optimizer và statistics.",
     toc)
if not NO_WRITE:
    print("built 5 pages")
