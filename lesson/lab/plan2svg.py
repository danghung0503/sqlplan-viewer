#!/usr/bin/env python3
"""Vẽ một showplan XML (.sqlplan) thành SVG, cùng một kiểu cho mọi plan.

  python3 plan2svg.py plans/03a.sqlplan -o ../assets/plan-03a.svg [--title "..."]
  python3 plan2svg.py --all            # vẽ lại mọi plan được liệt kê trong FIGS bên dưới

Quy ước hình (giống cửa sổ plan của SSMS, đọc PHẢI → TRÁI):
  - Mỗi hộp là một toán tử vật lý: tên, bảng.index, % chi phí ước tính (thanh ngang),
    số dòng thực / ước tính, số lần chạy nếu > 1, điều kiện seek / predicate rút gọn.
  - Màu: xanh = Seek (đi theo B-tree); gỉ sắt = Lookup / Spool (cái giá phải trả thêm);
    xám = các toán tử khác (Scan, Join, Sort…). Thanh chi phí đỏ khi toán tử chiếm ≥ 50 %.
  - Mũi tên đi từ con sang cha (dữ liệu chảy sang trái), dày theo log10(số dòng thực).
  - Dòng đầu hình: logical reads, CPU, elapsed (từ results/*.json), cost estimated của câu lệnh.
SVG tự chứa <style> dùng biến màu của lesson.css (có giá trị dự phòng) nên vừa nhúng được vào
bài giảng (theo giao diện sáng/tối) vừa mở riêng được / dùng lại trên slide.
"""
import argparse
import json
import math
import re
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

NS = "{http://schemas.microsoft.com/sqlserver/2004/07/showplan}"
HERE = Path(__file__).resolve().parent
W, H, GAP = 196, 92, 112
GX, GY = 22, 34
MX, TOP = 16, 62

STYLE = """
.pv-t{font-family:var(--font-ui,"Be Vietnam Pro",system-ui,sans-serif);fill:var(--ink,#17201c)}
.pv-op{font-size:12.5px;font-weight:600}
.pv-sm{font-size:10.5px;fill:var(--muted,#57635d)}
.pv-mono{font-family:var(--font-mono,"JetBrains Mono",Menlo,monospace);font-size:10px;fill:var(--muted,#57635d)}
.pv-head{font-size:13px;font-weight:600}
.pv-box{fill:var(--paper,#f4f6f3);stroke:var(--rule,#d6dcd8);stroke-width:1.5}
.pv-ok{fill:var(--accent-soft,#dcebe5);stroke:var(--accent,#146b55);stroke-width:1.5}
.pv-comp{fill:var(--comp-soft,#f3e3d8);stroke:var(--comp,#a24a1c);stroke-width:1.5}
.pv-bar0{fill:var(--rule,#d6dcd8)}
.pv-bar{fill:var(--faint,#7c8882)}
.pv-barhot{fill:var(--crash,#be2a31)}
.pv-hot{fill:var(--crash,#be2a31);font-weight:600}
.pv-ln{stroke:var(--faint,#7c8882);fill:none;stroke-linecap:round}
.pv-arrow{fill:var(--faint,#7c8882)}
.pv-bg{fill:var(--surface,#ffffff)}
.pv-warn{fill:var(--crash,#be2a31);font-size:11px;font-weight:600}
"""


def vn(n, dec=0):
    """Số kiểu Việt: 68.883 ; 5,47"""
    if n is None:
        return "?"
    if dec and abs(n - round(n)) > 1e-9:
        s = f"{n:,.{dec}f}"
    else:
        s = f"{round(n):,}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def short_expr(s, limit=30):
    if not s:
        return ""
    s = re.sub(r"\[TUNING_LAB\]\.\[(dbo|recon|lab)\]\.", "", s)
    s = re.sub(r"\[[a-z_0-9]+\]\.(\[[a-z_0-9]+\])", r"\1", s, flags=re.I)
    s = s.replace("[", "").replace("]", "")
    s = re.sub(r"\s+", " ", s)
    s = s.replace("CONVERT_IMPLICIT", "CONV_IMPL")
    s = re.sub(r"CONV_IMPL\([a-z0-9()]+,(@\w+),0\)", r"\1", s)
    s = re.sub(r"\((-?[\d.]+|N?'[^']*')\)", r"\1", s)
    return s if len(s) <= limit else s[: limit - 1] + "…"


def child_relops(el):
    out = []
    for c in el:
        if c.tag == NS + "RelOp":
            out.append(c)
        else:
            out.extend(child_relops(c))
    return out


class Node:
    def __init__(self, el):
        self.el = el
        self.phys = el.get("PhysicalOp")
        self.logical = el.get("LogicalOp")
        ix = el.find(NS + "IndexScan")
        if ix is not None and ix.get("Lookup") == "1" and self.phys == "Clustered Index Seek":
            self.phys = "Key Lookup"
        self.subtree = float(el.get("EstimatedTotalSubtreeCost", 0))
        self.est_rows = float(el.get("EstimateRows", 0))
        self.est_execs = 1 + float(el.get("EstimateRebinds", 0)) + float(el.get("EstimateRewinds", 0))
        rows = execs = 0
        rt = el.findall(f"{NS}RunTimeInformation/{NS}RunTimeCountersPerThread")
        for c in rt:
            rows += int(c.get("ActualRows", 0))
            execs += int(c.get("ActualExecutions", 0))
        self.act_rows = rows if rt else None
        self.act_execs = execs if rt else None
        obj = None
        for c in el:
            if c.tag != NS + "RunTimeInformation" and c.find(NS + "Object") is not None:
                obj = c.find(NS + "Object")
                break
        self.obj = ""
        if obj is not None:
            t = obj.get("Table", "").strip("[]")
            i = obj.get("Index", "").strip("[]")
            self.obj = t + ("." + i if i else "")
        # điều kiện: seek trước, rồi predicate
        self.cond = ""
        seek = el.find(f".//{NS}SeekPredicates")
        if seek is not None and self.phys in ("Index Seek", "Clustered Index Seek", "Key Lookup"):
            parts = []
            for sk in seek.iter(NS + "SeekKeys"):
                for rng in sk:
                    cols = [c.get("Column") for c in rng.iter(NS + "ColumnReference") if c.get("Column") and c.get("Table")]
                    so = rng.find(f".//{NS}RangeExpressions/{NS}ScalarOperator")
                    val = so.get("ScalarString") if so is not None else ""
                    tag = rng.tag.replace(NS, "")
                    op = {"Prefix": "=", "StartRange": rng.get("ScanType", ""), "EndRange": rng.get("ScanType", "")}.get(tag, "=")
                    op = {"GE": "≥", "GT": ">", "LE": "≤", "LT": "<", "EQ": "="}.get(op, op)
                    if cols:
                        parts.append(f"{cols[-1]}{op}{val}")
            if self.phys != "Key Lookup":
                self.cond = "seek: " + short_expr(" AND ".join(parts), 40)
        if not self.cond:
            pred = None
            for c in el:
                if c.tag != NS + "RunTimeInformation":
                    p = c.find(f"{NS}Predicate/{NS}ScalarOperator")
                    if p is not None:
                        pred = p.get("ScalarString")
                        break
            if pred:
                self.cond = "lọc: " + short_expr(pred, 34)
            elif self.phys in ("Hash Match", "Merge Join", "Nested Loops"):
                hk = el.find(f".//{NS}HashKeysProbe")
                if hk is None:
                    hk = el.find(f".//{NS}InnerSideJoinColumns")
                if hk is not None:
                    cols = [c.get("Column") for c in hk.iter(NS + "ColumnReference")]
                    self.cond = "key: " + short_expr(", ".join(cols), 34)
        self.warn = []
        w = el.find(NS + "Warnings")
        if w is not None:
            for c in w:
                self.warn.append(c.tag.replace(NS, ""))
        self.children = [Node(c) for c in child_relops(el)]
        self.own = max(0.0, self.subtree - sum(c.subtree for c in self.children))

    @property
    def label(self):
        p, l = self.phys, self.logical
        if p == "Key Lookup":
            return "Key Lookup"
        if l and l != p and p in ("Hash Match", "Nested Loops", "Merge Join", "Table Spool", "Index Spool",
                                   "Parallelism", "Sort", "Row Count Spool"):
            l = {"Inner Join": "Inner Join", "Aggregate": "Aggregate", "Gather Streams": "Gather",
                 "Repartition Streams": "Repartition", "Distribute Streams": "Distribute",
                 "Left Outer Join": "Left Outer", "Left Anti Semi Join": "Anti Semi",
                 "Left Semi Join": "Semi Join", "Right Semi Join": "Right Semi",
                 "Lazy Spool": "Lazy", "Eager Spool": "Eager", "Distinct Sort": "Distinct",
                 "TopN Sort": "Top N"}.get(l, l)
            return f"{p} ({l})"
        return p

    def kind(self):
        if "Seek" in self.phys and self.phys != "Key Lookup":
            return "pv-ok"
        if "Lookup" in self.phys or "Spool" in self.phys:
            return "pv-comp"
        return "pv-box"


def layout(root):
    """SSMS: cha nằm cùng hàng với con đầu; mỗi con tiếp theo xuống hàng mới."""
    rows = [0]
    pos = []

    def walk(n, depth):
        n.depth, n.row = depth, rows[0]
        pos.append(n)
        for i, c in enumerate(n.children):
            if i > 0:
                rows[0] += 1
            walk(c, depth + 1)

    walk(root, 0)
    return pos, rows[0] + 1


def find_metrics(label):
    for f in sorted((HERE / "results").glob("*.json")):
        for s in json.loads(f.read_text()):
            if s["label"] == label:
                return s
    return None


def render(plan_path, out_path, title=None, idx=0):
    xml = Path(plan_path).read_text()
    root_el = ET.fromstring(xml)
    stmts = root_el.findall(f".//{NS}StmtSimple")
    stmt = [s for s in stmts if s.find(f".//{NS}QueryPlan") is not None][idx]
    qp = stmt.find(f".//{NS}QueryPlan")
    top = child_relops(qp)[0]
    root = Node(top)
    total = root.subtree or 1e-9
    nodes, nrows = layout(root)
    maxd = max(n.depth for n in nodes)
    label = Path(plan_path).stem
    m = find_metrics(re.sub(r"_\d+$", "", label))
    uid = re.sub(r"[^a-z0-9]", "", label.lower())
    # Bố cục như SSMS: gốc ở trái, con ở phải; dữ liệu chảy từ phải sang trái.
    # Tiêu đề / số đo nằm ở HTML ngay trên hình; trong hình chỉ còn cảnh báo.
    warns = []
    if qp.find(f".//{NS}MissingIndexes") is not None:
        g = qp.find(f".//{NS}MissingIndexGroup")
        warns.append(f"gợi ý missing index (impact {vn(float(g.get('Impact')), 1)} %)")
    for c in qp.iter(NS + "PlanAffectingConvert"):
        warns.append("chuyển kiểu ngầm: " + short_expr(c.get("Expression"), 20))
        break
    dop = qp.get("DegreeOfParallelism")
    if dop and dop not in ("0", "1"):
        warns.append(f"parallel DOP {dop}")
    top0 = 12 + 15 * len(warns) + (6 if warns else 0)
    width = max(MX * 2 + (maxd + 1) * (W + GAP) - GAP, 300 if warns else 0)
    height = top0 + nrows * (H + GX) - GX + 10
    o = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" aria-label="Execution plan {escape(label)}" class="plan-svg">')
    o.append(f"<style>{STYLE}</style>")
    o.append(f'<rect class="pv-bg" x="0" y="0" width="{width}" height="{height}" rx="8"/>')
    for i, w in enumerate(warns):
        o.append(f'<text class="pv-t pv-warn" x="{MX}" y="{20 + 15 * i}">{escape(w)}</text>')

    def xy(n):
        return MX + n.depth * (W + GAP), top0 + n.row * (H + GX)

    # mũi tên: từ cạnh trái hộp con sang cạnh phải hộp cha (dữ liệu chảy phải → trái)
    for n in nodes:
        px, py = xy(n)
        for i, c in enumerate(n.children):
            cx, cy = xy(c)
            rows = c.act_rows if c.act_rows is not None else c.est_rows * (c.act_execs or c.est_execs)
            sw = 1.2 + 2.3 * math.log10(max(rows, 0) + 1)
            y0 = cy + 30
            y1 = py + 30 + min(i * 12, 48)
            x1 = px + W
            mid = x1 + 20 + sw / 2
            ah = max(5.0, sw * 0.9 + 3)
            o.append(f'<path class="pv-ln" stroke-width="{sw:.1f}" d="M{cx},{y0} H{mid} V{y1} H{x1 + ah * 1.4:.1f}"/>')
            o.append(f'<path class="pv-arrow" d="M{x1 + 1},{y1} L{x1 + ah * 1.6 + 1:.1f},{y1 - ah:.1f} L{x1 + ah * 1.6 + 1:.1f},{y1 + ah:.1f} z"/>')
            o.append(f'<text class="pv-t pv-mono" x="{mid + sw / 2 + 4:.1f}" y="{y0 - sw / 2 - 4:.1f}">{vn(rows)} dòng</text>')
    # hộp
    hot = max(nodes, key=lambda n: n.own)
    for n in nodes:
        x, y = xy(n)
        pct = 100 * n.own / total
        o.append("<g>")
        o.append(f'<rect class="{n.kind()}" x="{x}" y="{y}" width="{W}" height="{H}" rx="6"/>')
        lab = n.label if len(n.label) <= 28 else n.label[:27] + "…"
        o.append(f'<text class="pv-t pv-op" x="{x + 8}" y="{y + 17}">{escape(lab)}</text>')
        if n.obj:
            ob = n.obj.replace("TRANSACTION_", "").replace("NAPAS_", "N_")
            if len(ob) > 30 and "." in ob:      # tên dài: ưu tiên tên index (bảng đã có ở dòng đầu hình)
                ob = ob.split(".", 1)[1]
            ob = ob if len(ob) <= 33 else ob[:32] + "…"
            o.append(f'<text class="pv-t pv-mono" x="{x + 8}" y="{y + 31}">{escape(ob)}</text>')
        bw = W - 16
        o.append(f'<rect class="pv-bar0" x="{x + 8}" y="{y + 38}" width="{bw}" height="5" rx="2"/>')
        o.append(f'<rect class="{"pv-barhot" if pct >= 50 else "pv-bar"}" x="{x + 8}" y="{y + 38}" width="{max(1.5, bw * pct / 100):.1f}" height="5" rx="2"/>')
        cls = "pv-t pv-sm pv-hot" if pct >= 50 else "pv-t pv-sm"
        cost_txt = f"cost {vn(pct, 0) if pct >= 1 or pct == 0 else '<1'} %"
        if n is hot and pct >= 30 and len(nodes) > 1:
            cost_txt += " · đắt nhất plan"
        o.append(f'<text class="{cls}" x="{x + 8}" y="{y + 56}">{escape(cost_txt)}</text>')
        est_total = n.est_rows * n.est_execs
        if n.act_rows is not None:
            rows_txt = f"thực {vn(n.act_rows)} / ước {vn(est_total, 1 if est_total < 100 else 0)} dòng"
        else:
            rows_txt = f"ước {vn(est_total, 1 if est_total < 100 else 0)} dòng"
        o.append(f'<text class="pv-t pv-sm" x="{x + 8}" y="{y + 70}">{escape(rows_txt)}</text>')
        line = n.cond
        if n.act_execs and n.act_execs > 1 and not n.phys.startswith("Parallelism"):
            line = f"chạy {vn(n.act_execs)} lần" + (" · " + n.cond if n.cond and len(n.cond) < 16 else "")
        if n.warn:
            line = "⚠ " + ", ".join(n.warn)
        if line:
            cls2 = "pv-t pv-warn" if n.warn else "pv-t pv-mono"
            o.append(f'<text class="{cls2}" x="{x + 8}" y="{y + 84}">{escape(short_expr(line, 27) if line.startswith(("seek", "lọc", "key")) else line[:32])}</text>')
        o.append("</g>")
    o.append("</svg>")
    Path(out_path).write_text("\n".join(o) + "\n")
    return out_path


# Danh sách hình plan dùng trong bài giảng: nhãn plan -> tiêu đề ngắn.
FIGS = {
    "16a": "CTE dùng một lần",
    "16b": "derived table, cùng logic",
    "16g": "CTE, câu ngoài không dùng SUM(amt)",
    "16c": "CTE dùng hai lần",
    "16d": "SELECT … INTO #s một lần",
    "16e": "CTE đệ quy sinh 100.000 số",
    "16f": "GENERATE_SERIES 100.000 số",
    "17a": "INSERT 620.004 dòng vào #t",
    "17b": "INSERT 620.004 dòng vào @t",
    "17c": "#t, STATUS = '01'",
    "17d": "@t, STATUS = '01'",
    "17e": "#t, STATUS = '00'",
    "17f": "@t, STATUS = '00'",
    "18a1": "ước 186.001 dòng, thực 0: cấp 68 MB", "18b": "RECOMPILE: ước đúng, cấp 1 MB",
    "18c": "@t: ước 787, thực 580.201 → Sort spill", "18d": "#t: ước đúng, không spill",
    "01e": "seek theo PK DETAIL_ID = 1000: 3 page",
    "02a": "WHERE DETAIL_ID = 1000",
    "02b": "lọc ORG_TRANS_DATE một ngày, chưa có index",
    "02c": "DETAIL_ID BETWEEN 1 AND 100000",
    "02d": "TOP 50 không ORDER BY",
    "03a": "ORG_FT = @ft, lấy nhiều cột",
    "03b": "COUNT(*) … ORG_FT = @ft",
    "03c": "chỉ DETAIL_ID … ORG_FT = @ft",
    "03d": "DETAIL_ID, ORG_TRANS_AMOUNT … ORG_FT = @ft",
    "03t_6000_auto": "6.000 dòng: optimizer còn chọn seek + lookup",
    "03t_8000_auto": "8.000 dòng: optimizer đổi sang scan",
    "04a": "trang 1 màn hình đối soát: covering index",
    "04b": "ép index chỉ có COMPARE_ID",
    "04c": "thêm ORG_TRANS_AMOUNT: optimizer chọn scan có thứ tự",
    "04d": "thêm ORG_TRANS_AMOUNT, ép IX_COMPARE_STATUS_PAGE",
    "04e": "bảng clustered: 1.000 Key Lookup",
    "04f": "heap: 1.000 RID Lookup",
    "05a": "STATUS = '00' (93,6 %): scan",
    "05a2": "STATUS = '00', ép index: 580.201 lookup",
    "05b": "STATUS = '01' (0,55 %): seek + lookup",
    "05e": "STATUS = '03' (5,3 %): scan",
    "05c": "ORG_FT = @ft: 1 dòng",
    "06a": "4 cột trong index",
    "06b": "SELECT * cùng điều kiện",
    "06c": "SELECT * 95.000 dòng: scan",
    "06d": "chỉ cột cần, 95.000 dòng: seek",
    "07a": "COMPARE_ID + STATUS: seek 2 cột",
    "07b": "chỉ STATUS: scan cả index",
    "07c": "chỉ COMPARE_ID: seek cột đầu",
    "07d": "index (STATUS, COMPARE_ID): seek",
    "07e": "COMPARE_ID range + STATUS trên (COMPARE_ID, STATUS)",
    "07f": "cùng điều kiện trên (STATUS, COMPARE_ID)",
    "07n1": "NAPAS: TOP 50 ORDER BY DETAIL_ID",
    "07n2": "NAPAS: ORDER BY COMPARE_ID, DETAIL_ID",
    "07n3": "NAPAS: tắt row goal",
    "07n4": "NAPAS: ép IX_NAPAS_CMP_HDR",
    "08a": "range ngày: seek",
    "08b": "CONVERT(VARCHAR(8), cột, 112): scan",
    "08c": "CAST(cột AS DATE): vẫn seek",
    "08d": "YEAR() / MONTH(): scan",
    "08e": "range tháng: seek",
    "08f": "LIKE 'tiền tố%': seek",
    "08g": "LIKE '%hậu tố': seek trên toàn range",
    "08h": "so với NVARCHAR: CONVERT_IMPLICIT",
    "08i": "CAST tham số về VARCHAR: seek",
    "08j": "TAG LIKE '%kw%': scan 620.004 dòng",
    "08k": "CONTAINS full-text",
    "09a": "trang 1 màn hình chi tiết + 2 phía",
    "09b": "trang 400 (OFFSET 19.950)",
    "09c": "COUNT_BIG trên bảng chi tiết",
    "09d": "đếm qua header",
    "09e": "đếm theo ngày và trạng thái",
    "10a": "50 dòng: Nested Loops",
    "10b": "500.000 dòng: Hash Match",
    "10c": "500.000 dòng, ép LOOP JOIN",
    "10d": "1.000 dòng: optimizer tự chọn",
    "10e": "toàn bảng ⋈ VPB: Merge Join",
    "10f": "toàn bảng ⋈ VPB: ép Hash",
    "11a": "đếm theo trạng thái: Hash Aggregate",
    "11b": "đếm theo COMPARE_ID, trạng thái: Stream",
    "11c": "đếm theo ngày: Hash",
    "11d": "tính lại header lần 760",
    "11e": "tính lại header lần 922",
    "12a": "tương quan, SQL Server 2019 (compat 150)",
    "12b": "tương quan, SQL Server 2022 (compat 160)",
    "12c": "CTE + JOIN",
    "12d": "toàn bảng: tương quan, SQL Server 2022 (compat 160)",
    "12e": "toàn bảng: CTE + JOIN",
    "12f": "toàn bảng: window MAX() OVER",
    "13e": "COMPARE_ID = 752: EQ_ROWS",
    "13f": "COMPARE_ID từ header (JOIN): density",
    "13m": "header trỏ tới 760: ước 5.794, thực 500.000",
    "13n": "biến cục bộ: ước theo density",
    "13j": "IN (752) đã resolve",
    "13i": "lần 1 @cid = 752",
    "13k": "lần 2 @cid = 760, plan của 752",
    "13l": "760 + RECOMPILE",
    "13v": "sau ROLLBACK: stats tự cập nhật lấy mẫu",
    "13w": "sau UPDATE STATISTICS FULLSCAN",
    "14p": "procedure trang chi tiết",
    "14q": "procedure, lần đầu 752",
    "14r": "procedure 760, plan của 752",
    "14s": "procedure 760 WITH RECOMPILE",
    "14a": "scalar UDF inline",
    "14b": "scalar UDF INLINE = OFF",
    "14c": "biểu thức thẳng",
    "14f": "so chuỗi đúng định dạng",
    "14d": "inline TVF",
    "14e": "inline TVF + CROSS APPLY",
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("plan", nargs="?")
    ap.add_argument("-o", "--out")
    ap.add_argument("--title")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    if a.all:
        outdir = HERE.parent / "assets"
        outdir.mkdir(exist_ok=True)
        for lab, ttl in FIGS.items():
            p = HERE / "plans" / f"{lab}.sqlplan"
            if not p.exists():
                print("thiếu", p)
                continue
            render(p, outdir / f"plan-{lab}.svg", ttl)
        print(f"đã vẽ {len(FIGS)} plan vào {outdir}")
    else:
        render(a.plan, a.out or Path(a.plan).with_suffix(".svg"), a.title)


if __name__ == "__main__":
    main()
