#!/usr/bin/env python3
"""Sinh deck HTML 32 slide cũ (slides/deck-legacy.html, không commit) từ cùng nguồn với bài giảng.
Từ 2026-12-15 slides/deck.html là deck seminar 57 slide biên soạn tay (SQL-Server-Query-Tuning v1.2): sửa trực tiếp file đó, script này không ghi đè.

  python3 build_slides.py

Số đo và câu SQL lấy từ build_lesson (import, không ghi trang), hình lấy từ ../assets/*.svg và nhúng thẳng vào deck.
Outline đã duyệt: slides/outline.md. Slide không hỏi khán giả; demo nào cũng hiện câu SQL.
Phím: ← → / Space / PageUp PageDown, Home End, N = ghi chú người nói, F = toàn màn hình, T = sáng/tối.
"""
from html import escape
from pathlib import Path

import build_lesson as L
from concepts import Fig, ASSETS

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "slides" / "deck-legacy.html"
vn, N, T, RES, reads = L.vn, L.N, L.T, L.RES, L.reads


# ------------------------------------------------------------------ hình tĩnh thay cho mô phỏng
def fig_btree_range():
    """Hình cho slide (chữ to): point seek vs range seek trên PK_TRANSACTION_COMPARE_DETAIL."""
    leaf = int(L.PK0[3])
    c02 = next(o for o in RES["02c"]["plans"][0]["ops"] if o["physical"] == "Clustered Index Seek")
    f = Fig("fig-btree-range", 340, "Point seek đọc 3 page; range seek đi xuống một lần rồi đọc dọc leaf level — cả hai đều ghi Clustered Index Seek", w=600)
    sel = 'svg[aria-labelledby="fig-btree-range-t"]'
    f.o.append(f"<style>{sel} .c-t{{font-size:15px}}{sel} .c-b{{font-size:16px}}{sel} .c-s{{font-size:14px}}{sel} .c-m{{font-size:13.5px}}</style>")
    f.text(14, 26, "Cùng tên “Clustered Index Seek”, số page khác hẳn", "c-b")
    panels = [(10, "DETAIL_ID = 1000", (1, 1), "c-ok", f"point seek: {N('02a')} page", "02a · root + giữa + 1 page lá"),
              (305, "BETWEEN 1 AND 100000", (0, 6), "c-comp", f"range seek: {N('02c')} page",
               f"02c · {vn(c02['actual_rows'])} dòng, dọc ~{vn(reads('02c') - 2)} page lá")]
    for x0, title, (first, last), cls, big, small in panels:
        f.box(x0, 40, 285, 260, "c-box")
        f.text(x0 + 12, 64, title, "c-m")
        cx = x0 + 142
        f.box(cx - 36, 78, 72, 30, "c-ok")
        f.text(cx, 98, "root", "c-s", "middle")
        mids = [x0 + 48, x0 + 142, x0 + 236]
        mid = mids[0] if first == 0 else mids[1]
        for mx in mids:
            f.box(mx - 38, 128, 76, 30, "c-ok" if mx == mid else "c-box")
            f.text(mx, 148, "giữa", "c-s", "middle")
        f.line(f"M{cx},108 L{mid},128", "c-lok")
        lx = [x0 + 12 + i * 38 for i in range(7)]
        for i, x in enumerate(lx):
            f.box(x, 184, 32, 30, cls if first <= i <= last else "c-box", 4)
            f.text(x + 16, 204, "…" if i == 5 else "lá", "c-s", "middle")
        f.line(f"M{mid},158 L{lx[first] + 16},184", "c-lok")
        if last > first:
            f.arrow(f"M{lx[first] + 16},226 L{lx[last] + 16},226", "comp")
        f.text(x0 + 12, 262, big, "c-b")
        f.text(x0 + 12, 284, small, "c-s")
    f.text(12, 326, f"620.004 dòng trên {vn(leaf)} page lá ≈ {vn(620004 / leaf, 1)} dòng mỗi page.", "c-s")
    f.save()


def fig_sniffing():
    f = Fig("fig-sniffing", 300, "Plan cache giữ plan của lần compile đầu; chạy với giá trị có phân bố khác thì đọc gấp hàng trăm lần")
    f.text(16, 24, "Plan trong cache × giá trị lúc chạy (số đo thật, logical reads · elapsed)", "c-b")
    cols = [("COMPARE_ID = 752", "4 dòng"), ("COMPARE_ID = 760", "500.000 dòng")]
    rows = [("Plan compile cho 752", "Index Seek + Key Lookup"), ("Plan compile cho 760", "Clustered Index Scan")]
    cells = {(0, 0): ("13i", "c-ok", "khớp"), (0, 1): ("13k", "c-crash", "plan sai phân bố"),
             (1, 0): ("13n", "c-box", "thừa, không tệ"), (1, 1): ("13l", "c-ok", "khớp (RECOMPILE)")}
    for j, (a, b) in enumerate(cols):
        x = 250 + j * 250
        f.text(x + 115, 58, a, "c-b", "middle")
        f.text(x + 115, 74, b, "c-s", "middle")
    for i, (a, b) in enumerate(rows):
        y = 88 + i * 92
        f.text(24, y + 38, a, "c-b")
        f.text(24, y + 56, b, "c-s")
        for j in range(2):
            lab, cls, tag = cells[(i, j)]
            x = 250 + j * 250
            f.box(x, y, 230, 80, cls)
            f.text(x + 115, y + 32, f"{vn(reads(lab))} reads", "c-b", "middle")
            f.text(x + 115, y + 52, f"{T(lab)} ms · {tag}", "c-s", "middle")
            f.text(x + 220, y + 72, lab, "c-m", "end")
    f.text(24, 288, "Ô 752 × plan scan lấy từ 13n (biến cục bộ → plan scan, cùng dạng query). PSP không áp dụng cho câu này ở lab.", "c-s")
    f.save()


fig_btree_range()
fig_sniffing()


# ------------------------------------------------------------------ dựng slide
def svg(name):
    return (ASSETS / f"{name}.svg").read_text().strip()


def met(label):
    s = RES[label]
    parts = [f"<b>{N(label)}</b> reads"] if s["tables"] else []
    if s["times"]:
        parts += [f"CPU {T(label, 'cpu_ms')} ms", f"elapsed {T(label)} ms"]
    return " · ".join(parts)


def card(label, note, sql=None, metrics=None):
    sql = sql or L.fmt_sql(L.SQL[label], 58)
    m = metrics if metrics is not None else met(label)
    return (f'<div class="d"><p class="d-h"><code>{label}</code> {note}</p>'
            f'<pre><code class="language-sql">{escape(sql.strip())}</code></pre><p class="d-m">{m}</p></div>')


SLIDES = []


def slide(title, part="", fig=None, demos=(), points=(), notes="", body="", cls="", grid=False):
    SLIDES.append(dict(title=title, part=part, fig=fig, demos=demos, points=points, notes=notes, body=body, cls=cls, grid=grid))


P0, P1, P2, P3 = "Phần 0 · Cách thực thi query trong SQL Server", "Phần 1 · Cấu trúc lưu trữ và index", "Phần 2 · Query optimizer và execution plan", "Phần 3 · Statistics, đơn vị thực thi, tuning"

# ---- Mở đầu
slide("Tối ưu truy vấn SQL Server: từ cấu trúc lưu trữ tới execution plan", cls="cover",
      body='<p class="sub">Mọi demo chạy thật trên bản sao dữ liệu đối soát · SQL Server 2022 · mini PC</p>'
           '<p class="sub2">TRANSACTION_COMPARE_DETAIL 620.004 dòng · VPB / MERCHANT 616.603 · NAPAS 2.963.123</p>',
      notes="Toàn bộ số trong deck là số đo trên bản sao TUNING_LAB.recon; plan gốc ở lab/plans, kết quả ở lab/results.")
slide("Cùng một bảng 620.004 dòng: một câu đọc 3 page, câu kia đọc 27.029 page", "Mở đầu",
      demos=[card("02a", "lọc theo khoá chính"), card("02b", "lọc theo ngày giao dịch (không có index)")],
      body=f'<div class="big"><div><b>{N("02a")}</b><span>page · 02a</span></div><div><b>{N("02b")}</b><span>page · 02b</span></div></div>',
      notes="Hai câu khác điều kiện và mục đích; đây không phải phép so seek tốt / scan xấu mà là câu hỏi cả buổi sẽ trả lời.")
slide("Bài trả lời 4 câu hỏi", "Mở đầu", cls="text",
      body='<ol class="q4"><li><b>SQL Server lưu dữ liệu ở đâu, đọc theo đơn vị nào?</b><span>Phần 0–1: page 8 KB, buffer pool</span></li>'
           '<li><b>Index giúp tìm đúng page thế nào?</b><span>Phần 1: B+ tree, clustered, non-clustered, covering</span></li>'
           '<li><b>Vì sao có index mà SQL Server vẫn không dùng?</b><span>Phần 1–2: tipping point, SARGability</span></li>'
           '<li><b>Ai quyết định cách đọc, dựa vào đâu?</b><span>Phần 2–3: optimizer, statistics, plan cache</span></li></ol>')

# ---- Phần 0
slide("Một câu SQL đi qua optimizer rồi mới tới storage engine", P0, fig="fig-journey",
      points=["Hai giai đoạn: <b>quyết định</b> cách chạy (dựa vào ước tính) và <b>chạy thật</b> (trên dữ liệu thật).",
              "Vì vậy index đúng mà plan vẫn tệ được, và cùng một câu có thể nhanh với tham số này, chậm với tham số khác."],
      notes="Optimizer chưa chạy gì cả: ước số dòng từ statistics, tính cost, chọn plan, lưu plan cache.")
slide("Logical reads đếm lượt đọc page, không đếm số page", P0,
      demos=[card("05a", "scan cả bảng"), card("05a2", "ép index: 580.201 Key Lookup")],
      body=f'<div class="big"><div><b>{N("05a2")}</b><span>logical reads · 05a2</span></div><div><b>{N("05a")}</b><span>page của cả bảng</span></div></div>',
      points=["Mỗi Key Lookup đi lại 3 page của cây: cùng một page bị đọc nhiều lần.",
              f"Đọc từ RAM vẫn tốn CPU: {T('05a2', 'cpu_ms')} ms so với {T('05a', 'cpu_ms')} ms của scan."])
_b = RES["02b"]
_a03 = next(iter(RES["03a"]["tables"].values()))
slide("Mỗi con số trả lời một câu hỏi khác nhau", P0,
      demos=[card("02b", "parallel scan"), card("02c", "range seek")],
      body=L.table(["Con số", "Nghĩa", "Ví dụ"], [
          ["Logical reads", "lượt đọc page qua buffer pool", f"02b: {N('02b')}"],
          ["Physical reads", "page đọc từ đĩa vì chưa có trong RAM", f"03a cache lạnh: {_a03['physical_reads']}"],
          ["Read-ahead", "page nạp trước cho scan", f"05a: {vn(next(iter(RES['05a']['tables'].values()))['read_ahead'])}"],
          ["CPU time", "tổng CPU của mọi thread", f"02b: {T('02b', 'cpu_ms')} ms / {_b['plans'][0]['dop']} thread"],
          ["Elapsed", "thời gian thật", f"02b: {T('02b')} ms; 02c: {T('02c')} ms (CPU {T('02c', 'cpu_ms')})"],
          ["Estimated cost", "đơn vị trừu tượng, không phải giây", f"02b: {vn(_b['plans'][0]['est_cost'], 1)}"]]),
      notes="CPU > elapsed khi chạy song song; elapsed > CPU là phần chờ.")
slide("So logical reads trước; elapsed cao mà CPU, reads thấp là đang chờ", P0, cls="text",
      body='<div class="tri"><div><b>Đọc nhiều</b><span>logical reads cao</span><i>index, SARGability, lookup</i></div>'
           '<div><b>Tính nhiều</b><span>CPU cao, reads bình thường</span><i>UDF, hash, sort, hàm trên cột</i></div>'
           '<div><b>Chờ</b><span>elapsed cao, CPU và reads thấp</span><i>lock, I/O, memory grant → waits, blocking</i></div></div>',
      points=["Logical reads ổn định giữa các lần chạy; CPU / elapsed dao động theo tải máy dùng chung.",
              "Chỉ dùng thời gian khi chênh lệch lớn, hoặc khi reads giống nhau (UDF, Phần 3)."])

# ---- Phần 1
slide("Dữ liệu nằm trong page 8 KB; slot array giữ thứ tự key", P1, fig="fig-page",
      demos=[card("01e", "đọc một dòng theo khoá")],
      points=["Header 96 byte · dòng ghi xuôi theo thứ tự chèn · slot 2 byte mọc ngược từ cuối page.",
              "Prev/Next nối các page cùng tầng: đó là thứ cho phép đọc một khoảng key."])
slide("Chèn vào giữa chỉ dời 2 byte slot, không dời dữ liệu", P1, fig="fig-slot-insert",
      points=["Thứ tự logic (key) tách khỏi vị trí vật lý.",
              f"Xoá: ghost record → ghost cleanup (~{L.GWAIT} s) → compaction khi cần chỗ liền; chỉ heap để lại slot rỗng.",
              "Không đủ chỗ cho dòng phải nằm ở page này → page split."],
      notes="Chi tiết DBCC PAGE (01g/01h) nằm trong bài giảng Phần 1.")
slide(f"Index là B+ tree 3 tầng: tìm một key đọc {N('01e')} page", P1, fig="fig-btree",
      demos=[card("01e", "seek PK DETAIL_ID = 1000")],
      points=[f"Root {L.ROOTP[3]} mục · {L.PK1[3]} page giữa · {vn(int(L.PK0[3]))} page lá · index_depth = 3.",
              "Chi phí point seek theo độ sâu cây, không theo số dòng: NAPAS 2,96 triệu dòng cũng 3 tầng."])
slide("“Index Seek” có thể đọc 3 page hoặc 4.158 page", P1, fig="fig-btree-range",
      demos=[card("02a", "point seek"), card("02c", "range seek ~100.000 dòng")],
      points=["Range seek: đi xuống một lần rồi đọc dọc leaf level.", "Nhìn số page thật sự đọc, không nhìn tên toán tử."])
slide("Clustered index: lá chính là dòng dữ liệu; scan không phải lúc nào cũng chậm", P1, fig="fig-seek-scan",
      demos=[card("02b", "scan cả bảng"), card("02d", "TOP 50: scan dừng sớm")],
      points=["PRIMARY KEY mặc định tạo clustered index (khi bảng chưa có và không ghi NONCLUSTERED).",
              f"02d scan chỉ {N('02d')} page: optimizer chọn index hẹp nhất và dừng ở 50 dòng."])
slide("Non-clustered thiếu cột thì phải Key Lookup cho từng dòng", P1, fig="fig-nc-lookup",
      demos=[card("03c", "chỉ cần DETAIL_ID (có sẵn ở lá)"), card("03a", "cần thêm cột ngoài index")],
      points=["Lá non-clustered = key của index + clustered key (DETAIL_ID).", "Mỗi dòng cần cột thiếu = một lần seek clustered (~3 page)."])
_tip_sql = "SELECT MAX(ORG_TRANS_AMOUNT)\nFROM recon.TRANSACTION_COMPARE_DETAIL {hint}\nWHERE ORG_FT BETWEEN @lo AND @hi   -- khoảng trả về N dòng\nOPTION (RECOMPILE, MAXDOP 1);"
slide("Quá tipping point, optimizer bỏ index và scan", P1, fig="chart-tipping",
      demos=[card("03t_6000", "6.000 dòng, optimizer tự chọn", _tip_sql.format(hint=""),
                  f"auto: <b>{N('03t_6000_auto')}</b> reads (seek + lookup) · ép scan {N('03t_6000_scan')}"),
             card("03t_8000", "8.000 dòng, ép seek bằng hint", _tip_sql.format(hint="WITH (INDEX(IX_CMP_DETAIL_ORG_FT))"),
                  f"seek: <b>{N('03t_8000_seek')}</b> reads · auto chọn scan {N('03t_8000_auto')}")],
      points=[f"Seek tới {vn(L.TIP_SEEK)} dòng, scan từ {vn(L.TIP_SCAN)} dòng (≈1,1 % — riêng bảng và index này).",
              "Optimizer so cost ước tính, không so reads: quanh điểm cắt hai cách có thể lệch nhau."])
slide("Covering index: màn hình đối soát đọc 3 page", P1, fig="fig-include",
      demos=[card("04a", "covering IX_COMPARE_STATUS_PAGE"), card("04b", "index chỉ có COMPARE_ID"),
             card("04c", "thêm 1 cột ngoài INCLUDE: optimizer tự chọn"), card("04d", "cùng câu, ép covering index + lookup")],
      points=["Cột lọc = trước, cột sắp sau, cột chỉ để trả về thì INCLUDE.", "Thêm một cột vào SELECT có thể làm hỏng covering."])
slide("Cột ít giá trị: index chỉ có ích khi hỏi giá trị hiếm", P1, fig="fig-selectivity",
      demos=[card("05a", "'00' = 93,6 % bảng"), card("05a2", "ép index cho '00'"), card("05b", "'01' = 3.401 dòng")],
      points=["Còn tuỳ phân bố dữ liệu, độ rộng index và index có phủ đủ cột hay không."])
slide("Thứ tự cột composite quyết định seek hay scan", P1, fig="fig-composite",
      demos=[card("07a", "có hai cột đầu"), card("07b", "thiếu cột đầu"), card("07e", "range đứng trước ="), card("07f", "= đứng trước range")],
      points=["Cột so sánh bằng trước, cột range / ORDER BY sau.", "Index (A, B) thay được (A), không thay được (B); SQL Server không có skip scan."])
_ins = ("INSERT lab.{t} (DETAIL_ID, COMPARE_ID, …12 cột…)\nSELECT DETAIL_ID, COMPARE_ID, …\nFROM recon.TRANSACTION_COMPARE_DETAIL\n"
        "WHERE DETAIL_ID BETWEEN 200001 AND 300000\nORDER BY ORG_FT OPTION (MAXDOP 1);")
slide("Mỗi index thêm cho đọc là tiền trả bằng ghi", P1,
      demos=[card("05w1", "bảng chỉ có PK", _ins.format(t="w_pk"), f"CPU {L.W1[0]} ms · elapsed <b>{L.W1[1]}</b> ms · {vn(int(L.WP['w_pk'][2]))} page"),
             card("05w2", "bảng có đủ 5 index như bản gốc", _ins.format(t="w_all"), f"CPU {L.W2[0]} ms · elapsed <b>{L.W2[1]}</b> ms · {vn(int(L.WP['w_all'][2]))} page")],
      body=f'<div class="big"><div><b>~{L._ratio(L.W2[1], L.W1[1])}×</b><span>elapsed INSERT 100.000 dòng</span></div><div><b>~{L._ratio(L.W2[0], L.W1[0])}×</b><span>CPU</span></div></div>',
      points=["Job import, compare, cập nhật trạng thái hàng loạt trả giá cho mỗi index của màn hình đọc."],
      notes="Heap/RID, extent/IAM, SELECT * để phụ lục: xem bài giảng Phần 1.")

# ---- Phần 2
slide("Đọc plan từ phải sang trái; 4 cặp số đáng nhìn", P2, fig="plan-03a",
      demos=[card("03a", "seek + Key Lookup")],
      body=L.table(["Thuộc tính", "Ví dụ"], [
          ["Estimated / Actual Rows", "13m: ước 5.794 / thực 500.000"],
          ["Actual Rows / Rows Read", f"13n: trả {vn(L.RT('13n', 'Clustered Index Scan', 'ActualRows'))} / đọc {vn(L.RT('13n', 'Clustered Index Scan', 'ActualRowsRead'))}"],
          ["Number of Executions", f"13k: Key Lookup {vn(L.OP('13k', 'Key Lookup')['actual_execs'])} lần"],
          ["Seek Predicate / Predicate", "định vị trong index / kiểm sau khi đọc"]]))
slide("Optimizer không chạy thử: chọn plan theo số dòng ước tính", P2, fig="fig-optimizer",
      demos=[card("04c", "TOP 50 + 1 cột ngoài index: optimizer chọn scan"), card("04d", "cùng câu, ép seek + 50 lookup")],
      points=["Ước sai làm tăng nguy cơ chọn plan tệ, dù index đúng.", "Cost là đơn vị trừu tượng, không phải giây."])
slide("Bọc cột trong hàm làm mất seek (trừ vài ngoại lệ)", P2, fig="fig-sarg",
      demos=[card("08a", "range nửa mở trên cột trần"), card("08b", "CONVERT trên cột"), card("08c", "CAST AS DATE: dynamic seek")],
      points=["Viết điều kiện ngày dạng <code>&gt;= đầu AND &lt; đầu kế tiếp</code>; đừng dựa vào ngoại lệ CAST."])
slide("JDBC gửi NVARCHAR biến seek 3 page thành scan 2.776 page", P2, fig="plan-08h",
      demos=[card("08h", "tham số NVARCHAR, cột VARCHAR"), card("08i", "tham số VARCHAR")],
      points=["CONVERT_IMPLICIT nằm ở cột → mọi key phải đổi kiểu trước khi so.",
              "Java: <code>sendStringParametersAsUnicode=false</code> hoặc CAST tham số. Kết quả còn tuỳ collation — luôn kiểm plan."])
slide("Trang 400 đọc gấp 20 lần trang 1 dù cùng trả 50 dòng", P2,
      demos=[card("09a", "listCompareDetail trang 1"), card("09b", "trang 400 (OFFSET 19.950)")], grid=True,
      points=[f"Trang 1: {N('09a')} reads · trang 400: {N('09b')} reads, parallel + Hash Join + Sort.",
              "OFFSET không nhảy được; keyset pagination <code>WHERE DETAIL_ID &gt; @last</code> giữ chi phí như trang 1."])
slide("Không có join “tốt nhất”: Loops cho ít dòng, Hash cho nhiều", P2, fig="fig-joins",
      demos=[card("10a", "50 dòng → Nested Loops"), card("10b", "500.000 dòng → Adaptive Join chọn Hash"), card("10c", "ép LOOP JOIN cho 500.000 dòng")],
      points=["Plan sai join thường vì ước sai số dòng — sửa ước tính, đừng ép hint."])
slide("Subquery tương quan: SQL Server 2019 chạy lại 5.922 lần, SQL Server 2022 tự gỡ", P2, fig="fig-correlated",
      demos=[card("12a", "subquery tương quan, SQL Server 2019 (compat 150)"), card("12b", "cùng câu, SQL Server 2022 (compat 160)"), card("12c", "CTE: GROUP BY một lần rồi JOIN")],
      points=["Viết dạng tính-một-lần (CTE/JOIN, window) để không phụ thuộc optimizer có gỡ được hay không."])
slide("Case NAPAS: đổi ORDER BY không cứu được row goal", P2, fig="plan-07n1",
      demos=[card("07n1", "như service: ORDER BY DETAIL_ID + TOP"), card("07n3", "tắt row goal"), card("07n4", "ép IX_NAPAS_CMP_HDR")],
      points=["Row goal giả định dòng khớp rải đều; lần 930 dồn ở cuối bảng 2,96 triệu dòng.",
              "Đề xuất cho service: index (COMPARE_ID, DETAIL_ID) phủ đủ cột, hoặc tắt row goal cho câu này."])

# ---- Phần 3
slide("Optimizer đoán số dòng từ histogram", P3, fig="chart-histogram",
      demos=[card("13e", "hằng số 752: tra histogram"), card("13n", "biến cục bộ: dùng density"), card("13m", "COMPARE_ID lấy qua JOIN header")],
      points=["Histogram ≤ 200 bước + density = 1 / số giá trị khác nhau.", "Giá trị chỉ giúp khi optimizer thấy nó lúc compile."])
slide("Parameter sniffing: plan của 4 dòng chạy cho 500.000 dòng", P3, fig="fig-sniffing",
      demos=[card("13i", "lần đầu @cid = 752 → plan được cache"), card("13k", "@cid = 760 dùng lại plan"), card("13l", "760 với OPTION (RECOMPILE)")],
      points=["Sniffing tự nó có ích; hại khi plan được dùng lại cho phân bố khác.",
              "PSP (SQL Server 2022) không tạo biến thể cho câu này: plan 13k không có Dispatcher."])
slide("ROLLBACK vẫn làm statistics tự cập nhật lấy mẫu", P3, fig="chart-histogram",
      demos=[card("13v", "sau UPDATE 25.000 dòng + ROLLBACK"), card("13w", "sau UPDATE STATISTICS … WITH FULLSCAN")],
      points=["Ngưỡng từ SQL Server 2016 (compat ≥ 130): MIN(500 + 20 %·n, √(1000·n)) = 24.899 với n = 620.004.",
              f"Stats lấy mẫu mất bước 752 → {L.E('13v', 'Index Seek')}; FULLSCAN → {L.E('13w', 'Index Seek')}."])
slide("Cùng 13.179 reads, UDF không inline chậm gấp 13–40 lần", P3, fig="fig-proc-udf",
      demos=[card("14a", "scalar UDF được inline"), card("14b", "cùng UDF, WITH INLINE = OFF"), card("14f", "so chuỗi, không đổi kiểu")],
      points=["Chậm vì CPU, không vì I/O: logical reads không đổi chưa có nghĩa là hết chỗ tối ưu.",
              "Procedure cũng bị sniffing: 14r dùng lại plan của 752 → 1.501.368 reads."])
slide("Query chậm: đo, phân loại, sửa một yếu tố, đo lại", P3, fig="fig-tuning-flow", cls="flow",
      points=["Phân loại theo con số nổi bật nhất: logical reads cao là chuyện truy cập dữ liệu, CPU cao là chuyện tính toán.",
              "Elapsed cao, CPU và reads thấp → waits / blocking trước khi đụng index.",
              "Ước / thực lệch &gt; 10 lần → tìm nguồn sai ước tính trước khi thêm index.",
              "Mỗi lần chỉ sửa một yếu tố, rồi so số đo trước / sau."])

# ---- Kết
slide("3 điều mang về service", "Kết", cls="text",
      body='<ol class="q4"><li><b>Đo trước khi sửa</b><span><code>SET STATISTICS IO, TIME ON</code> + actual plan; so logical reads, rồi mới tới thời gian.</span></li>'
           '<li><b>Nhìn estimated / actual rows</b><span>Lệch nhiều lần là nơi plan bắt đầu sai: biến cục bộ, JOIN che giá trị, stats, sniffing.</span></li>'
           '<li><b>Index có giá</b><span>Covering cho màn hình đọc nhiều, nhưng mỗi index làm job ghi chậm thêm.</span></li></ol>'
           '<p class="sub2">Đề xuất cho reconciliation-service: phân trang NAPAS cần index (COMPARE_ID, DETAIL_ID) phủ cột hoặc tắt row goal — chưa áp dụng lên DB thật.</p>')

assert len(SLIDES) == 32, len(SLIDES)


def render(i, s):
    n = i + 1
    head = (f'<header><span class="part">{s["part"]}</span><span class="num">{n} / {len(SLIDES)}</span></header>'
            if s["cls"] != "cover" else "")
    h = f'<h1>{s["title"]}</h1>' if s["cls"] != "cover" else f'<h1 class="cover-t">{s["title"]}</h1>'
    pts = ('<ul class="pts">' + "".join(f"<li>{p}</li>" for p in s["points"]) + "</ul>") if s["points"] else ""
    demos = "".join(s["demos"])
    if s["cls"] in ("cover", "text"):
        main = s["body"] + pts
    else:
        many = s["grid"] or len(s["demos"]) >= 3 or max((len(d) for d in s["demos"]), default=0) > 1400
        has_left = bool(s["fig"] or s["body"])
        left = (f'<div class="fig">{svg(s["fig"])}</div>' if s["fig"] else "") + s["body"] + (pts if many and has_left else "")
        right = ("" if many and has_left else pts) + (f'<div class="demos{" grid" if many else ""}">{demos}</div>' if demos else "")
        main = (f'<div class="cols{" many" if many else ""}"><div class="l">{left}</div><div class="r">{right}</div></div>'
                if left else f'<div class="r only">{right}</div>')
    notes = f'<aside class="notes">{s["notes"]}</aside>' if s["notes"] else ""
    return f'<section class="slide {s["cls"]}" id="s{n}" data-n="{n}">{head}{h}{main}{notes}</section>'


HTML = '''<!doctype html>
<html lang="vi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Slide — Tuning query SQL Server</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&display=swap&subset=vietnamese">
<link rel="stylesheet" href="../assets/lesson.css"><script src="../assets/theme.js"></script>
<style>
html, body { margin: 0; height: 100%; background: #0d1210; overflow: hidden; }
.deck { position: fixed; inset: 0; }
.stage { width: 1280px; height: 720px; position: absolute; left: 50%; top: 50%; transform-origin: center; }
.slide { position: absolute; inset: 0; display: none; flex-direction: column; padding: 28px 44px 26px; box-sizing: border-box;
  background: var(--paper); color: var(--ink); font-family: var(--font-ui); border-radius: 6px; overflow: hidden; }
.slide.on { display: flex; }
.slide header { display: flex; justify-content: space-between; font-size: 13px; color: var(--muted); letter-spacing: .04em; margin-bottom: 6px; }
.slide header .part { color: var(--accent); font-weight: 700; text-transform: uppercase; font-size: 12px; letter-spacing: .08em; }
.slide h1 { font-family: var(--font-ui); font-size: 30px; line-height: 1.2; margin: 0 0 14px; font-weight: 700; letter-spacing: -.01em; max-width: 1150px; }
.cols { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: 24px; flex: 1; min-height: 0; }
.l { min-height: 0; display: flex; flex-direction: column; gap: 12px; justify-content: flex-start; }
.r { min-height: 0; overflow: auto; display: flex; flex-direction: column; gap: 10px; padding-right: 4px; }
.r.only { flex: 1; }
.fig svg { width: 100%; height: auto; max-height: 440px; display: block; }
.fig svg.plan-svg, .fig svg[class*="plan"] { max-height: 300px; }
.pts { margin: 0; padding-left: 20px; font-size: 16px; line-height: 1.45; }
.pts li { margin: 0 0 6px; }
.demos { display: flex; flex-direction: column; gap: 8px; }
.cols.many { grid-template-columns: minmax(0, 1fr) minmax(0, 1.5fr); }
.slide.flow .cols { grid-template-columns: minmax(0, 1.9fr) minmax(0, 1fr); }
.slide.flow .fig svg { max-height: 590px; }
.demos.grid { display: grid; grid-template-columns: 1fr 1fr; align-items: start; }
.many .pts { font-size: 15px; }
.many .d pre { font-size: 10.5px; }
.d { border: 1px solid var(--rule); border-radius: 8px; padding: 8px 10px; background: var(--surface); }
.d-h { margin: 0 0 4px; font-size: 13.5px; font-weight: 600; }
.d-h code { color: var(--accent); font-size: 13px; margin-right: 4px; }
.d pre { margin: 0; padding: 7px 9px; border-radius: 6px; background: var(--code-bg); font-size: 11.5px; line-height: 1.4; white-space: pre-wrap; overflow-wrap: anywhere; }
.d pre code { font-family: var(--font-mono); background: none; padding: 0; color: var(--code-ink); }
.d-m { margin: 5px 0 0; font-family: var(--font-mono); font-size: 12px; color: var(--muted); }
.d-m b { color: var(--ink); }
.big { display: flex; gap: 18px; }
.big div { flex: 1; border: 1px solid var(--rule); border-radius: 10px; padding: 14px 18px; background: var(--surface); }
.big b { display: block; font-size: 52px; line-height: 1; color: var(--accent); font-family: var(--font-ui); }
.big span { font-size: 14px; color: var(--muted); }
.table-wrap table { width: 100%; border-collapse: collapse; font-size: 14px; }
.table-wrap th, .table-wrap td { border-bottom: 1px solid var(--rule); padding: 6px 8px; text-align: left; vertical-align: top; }
.table-wrap th { font-size: 12px; text-transform: uppercase; letter-spacing: .05em; color: var(--muted); }
.cover { justify-content: center; padding: 60px 90px; background: linear-gradient(135deg, var(--accent-soft), var(--paper) 60%); }
.cover-t { font-size: 54px !important; max-width: 1000px; }
.sub { font-size: 22px; color: var(--ink); margin: 18px 0 6px; }
.sub2 { font-size: 16px; color: var(--muted); margin: 6px 0; }
.text .q4 { font-size: 22px; line-height: 1.35; padding-left: 30px; margin: 10px 0; }
.text .q4 li { margin-bottom: 18px; }
.text .q4 span { display: block; font-size: 17px; color: var(--muted); margin-top: 3px; }
.tri { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; margin: 10px 0 22px; }
.tri div { border: 1px solid var(--rule); border-radius: 10px; padding: 18px; background: var(--surface); }
.tri b { display: block; font-size: 26px; color: var(--accent); }
.tri span { display: block; font-size: 17px; margin: 6px 0; }
.tri i { font-size: 15px; color: var(--muted); }
.text .pts { font-size: 19px; }
.notes { display: none; position: absolute; left: 44px; right: 44px; bottom: 12px; padding: 10px 14px; border-radius: 8px;
  background: var(--accent-soft); border: 1px solid var(--accent); font-size: 14px; }
body.show-notes .notes { display: block; }
.ctrl { position: fixed; right: 14px; bottom: 12px; display: flex; gap: 6px; z-index: 5; opacity: .35; transition: opacity .2s; }
.ctrl:hover { opacity: 1; }
.ctrl button { font: 600 13px var(--font-ui, sans-serif); padding: 6px 10px; border-radius: 6px; border: 1px solid #3a4540; background: #1b2420; color: #e6ece9; cursor: pointer; }
.bar { position: fixed; left: 0; bottom: 0; height: 3px; background: var(--accent); transition: width .2s; z-index: 4; }
@media print {
  html, body { overflow: visible; height: auto; background: #fff; }
  .deck { position: static; display: block; } .stage { transform: none !important; width: 1280px; height: auto; }
  .slide { display: flex !important; position: relative; height: 720px; page-break-after: always; border-radius: 0; }
  .ctrl, .bar { display: none; } @page { size: 1280px 720px; margin: 0; }
}
</style></head>
<body><div class="deck"><div class="stage">
{slides}
</div></div>
<div class="bar"></div>
<div class="ctrl"><button data-a="prev" title="Slide trước (←)">←</button><button data-a="next" title="Slide sau (→)">→</button>
<button data-a="notes" title="Ghi chú người nói (N)">N</button><button data-a="theme" title="Sáng / tối (T)">T</button><button data-a="full" title="Toàn màn hình (F)">⛶</button></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/highlight.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/languages/sql.min.js"></script>
<script>
(function () {
  "use strict";
  window.hljs && hljs.highlightAll();
  var slides = [].slice.call(document.querySelectorAll(".slide")), stage = document.querySelector(".stage"), bar = document.querySelector(".bar");
  var cur = 0;
  function fit() { var s = Math.min(innerWidth / 1280, innerHeight / 720); stage.style.transform = "translate(-50%, -50%) scale(" + s + ")"; }
  function go(i) {
    cur = Math.max(0, Math.min(slides.length - 1, i));
    slides.forEach(function (s, k) { s.classList.toggle("on", k === cur); });
    bar.style.width = (100 * (cur + 1) / slides.length) + "%";
    if (location.hash !== "#" + (cur + 1)) history.replaceState(null, "", "#" + (cur + 1));
  }
  function theme() {
    var r = document.documentElement, dark = r.getAttribute("data-theme") ? r.getAttribute("data-theme") === "dark" : matchMedia("(prefers-color-scheme: dark)").matches;
    var t = dark ? "light" : "dark"; r.setAttribute("data-theme", t); try { localStorage.setItem("sd-theme", t); } catch (e) {}
  }
  function act(a) {
    if (a === "next") go(cur + 1); else if (a === "prev") go(cur - 1);
    else if (a === "notes") document.body.classList.toggle("show-notes");
    else if (a === "theme") theme();
    else if (a === "full") { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen(); }
  }
  addEventListener("keydown", function (e) {
    if (e.metaKey || e.ctrlKey || e.altKey) return;
    var k = e.key;
    if (k === "ArrowRight" || k === "PageDown" || k === " ") { e.preventDefault(); act("next"); }
    else if (k === "ArrowLeft" || k === "PageUp") { e.preventDefault(); act("prev"); }
    else if (k === "Home") go(0); else if (k === "End") go(slides.length - 1);
    else if (k === "n" || k === "N") act("notes"); else if (k === "t" || k === "T") act("theme"); else if (k === "f" || k === "F") act("full");
  });
  document.querySelector(".ctrl").addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) act(b.dataset.a); });
  addEventListener("resize", fit);
  addEventListener("hashchange", function () { go((parseInt(location.hash.slice(1), 10) || 1) - 1); });
  fit(); go((parseInt(location.hash.slice(1), 10) || 1) - 1);
  window.Deck = { go: go, count: slides.length, get cur() { return cur; } };
})();
</script></body></html>
'''
OUT.write_text(HTML.replace("{slides}", "\n".join(render(i, s) for i, s in enumerate(SLIDES))))
print(f"{OUT.relative_to(ROOT)}: {len(SLIDES)} slide, {OUT.stat().st_size // 1024} KB")
