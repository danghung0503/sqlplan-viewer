#!/usr/bin/env python3
"""Vẽ hai biểu đồ số đo thật từ out/ và results/ (chạy sau run_demo.sh):
  assets/chart-tipping.svg    logical reads của seek+lookup và scan theo số dòng (demo 03)
  assets/chart-histogram.svg  histogram statistics của IX_CMP_DETAIL_COMPARE (demo 13)
"""
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ASSETS = HERE.parent / "assets"
STYLE = """
.ch-t{font-family:var(--font-ui,"Be Vietnam Pro",system-ui,sans-serif);fill:var(--ink,#17201c);font-size:12px}
.ch-s{font-size:11px;fill:var(--muted,#57635d)}
.ch-m{font-family:var(--font-mono,"JetBrains Mono",Menlo,monospace);font-size:10.5px;fill:var(--muted,#57635d)}
.ch-h{font-size:13px;font-weight:600}
.ch-grid{stroke:var(--rule,#d6dcd8);stroke-width:1}
.ch-axis{stroke:var(--faint,#7c8882);stroke-width:1}
.ch-ok{stroke:var(--accent,#146b55);stroke-width:2.5;fill:none}
.ch-comp{stroke:var(--comp,#a24a1c);stroke-width:2.5;fill:none}
.ch-dot-ok{fill:var(--accent,#146b55)}
.ch-dot-comp{fill:var(--comp,#a24a1c)}
.ch-crash{fill:var(--crash,#be2a31)}
.ch-band{fill:var(--accent-soft,#dcebe5)}
.ch-band2{fill:var(--comp-soft,#f3e3d8)}
.ch-bar{fill:var(--faint,#7c8882);opacity:.55}
.ch-hot{fill:var(--comp,#a24a1c)}
.ch-eq{fill:var(--accent,#146b55)}
.ch-bg{fill:var(--surface,#ffffff)}
.ch-line-crash{stroke:var(--crash,#be2a31);stroke-width:1.5;stroke-dasharray:4 3}
"""


def vn(n):
    return f"{round(n):,}".replace(",", ".")


def tipping():
    d = {s["label"]: s for s in json.loads((HERE / "results/03_nonclustered_lookup.json").read_text())}
    T_ = "TRANSACTION_COMPARE_DETAIL"
    pts = []
    for n in [10, 100, 500, 1000, 1500, 2000, 3000, 4000, 6000, 6500, 7000, 7500, 8000, 12000, 20000, 50000]:
        if f"03t_{n}_auto" not in d:
            continue
        a, sk, sc = d[f"03t_{n}_auto"], d[f"03t_{n}_seek"], d[f"03t_{n}_scan"]
        rows = int(a["desc"].split("=")[1])
        auto = "seek" if any(o["physical"] == "Key Lookup" for o in a["plans"][0]["ops"]) else "scan"
        pts.append((rows, sk["tables"][T_]["logical_reads"], sc["tables"][T_]["logical_reads"], auto))
    last_seek = max(p[0] for p in pts if p[3] == "seek")
    first_scan = min(p[0] for p in pts if p[3] == "scan")
    W, Hh = 760, 380
    L, R, T, B = 70, 30, 60, 60
    xmin, xmax = math.log10(10), math.log10(100000)
    ymin, ymax = math.log10(10), math.log10(300000)
    X = lambda v: L + (math.log10(v) - xmin) / (xmax - xmin) * (W - L - R)
    Y = lambda v: Hh - B - (math.log10(v) - ymin) / (ymax - ymin) * (Hh - T - B)
    scan_reads = pts[-1][2]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {Hh}" role="img" aria-labelledby="chtipt">',
         f'<title id="chtipt">Logical reads của Index Seek + Key Lookup tăng theo số dòng, Clustered Index Scan giữ nguyên {vn(scan_reads)}; optimizer đổi sang scan giữa {vn(last_seek)} và {vn(first_scan)} dòng</title>',
         f"<style>{STYLE}</style>", f'<rect class="ch-bg" width="{W}" height="{Hh}" rx="8"/>']
    cut = (last_seek * first_scan) ** 0.5
    o.append(f'<rect class="ch-band" x="{X(10)}" y="{T}" width="{X(cut) - X(10):.1f}" height="{Hh - T - B}"/>')
    o.append(f'<rect class="ch-band2" x="{X(cut):.1f}" y="{T}" width="{X(100000) - X(cut):.1f}" height="{Hh - T - B}"/>')
    o.append(f'<text class="ch-t ch-s" x="{X(12):.1f}" y="{T + 16}">optimizer chọn Seek + Key Lookup</text>')
    o.append(f'<text class="ch-t ch-s" x="{X(cut) + 8:.1f}" y="{Hh - B - 8}">chọn Clustered Index Scan</text>')
    for v in [10, 100, 1000, 10000, 100000]:
        o.append(f'<line class="ch-grid" x1="{X(v):.1f}" x2="{X(v):.1f}" y1="{T}" y2="{Hh - B}"/>')
        o.append(f'<text class="ch-t ch-m" x="{X(v):.1f}" y="{Hh - B + 16}" text-anchor="middle">{vn(v)}</text>')
        o.append(f'<line class="ch-grid" x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>')
        o.append(f'<text class="ch-t ch-m" x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end">{vn(v)}</text>')
    o.append(f'<text class="ch-t ch-s" x="{(L + W - R) / 2}" y="{Hh - 18}" text-anchor="middle">số dòng thoả ORG_FT BETWEEN @lo AND @hi trên 620.004 dòng (thang log)</text>')
    o.append(f'<text class="ch-t ch-s" x="16" y="{T - 12}">logical reads (thang log)</text>')
    o.append(f'<text class="ch-t ch-h" x="16" y="24">Tipping point: seek + key lookup thắng tới khoảng {vn(last_seek)}–{vn(first_scan)} dòng (≈1,1–1,2 % bảng)</text>')
    seek = " ".join(f"{'M' if i == 0 else 'L'}{X(p[0]):.1f},{Y(p[1]):.1f}" for i, p in enumerate(pts))
    scan = " ".join(f"{'M' if i == 0 else 'L'}{X(p[0]):.1f},{Y(p[2]):.1f}" for i, p in enumerate(pts))
    o.append(f'<path class="ch-comp" d="{seek}"/>')
    o.append(f'<path class="ch-ok" d="{scan}"/>')
    for p in pts:
        o.append(f'<circle class="ch-dot-comp" cx="{X(p[0]):.1f}" cy="{Y(p[1]):.1f}" r="3.5"/>')
        o.append(f'<circle class="ch-dot-ok" cx="{X(p[0]):.1f}" cy="{Y(p[2]):.1f}" r="3.5"/>')
    last = pts[-1]
    o.append(f'<text class="ch-t ch-s" x="{X(last[0]) - 14:.1f}" y="{Y(last[1]) + 4:.1f}" text-anchor="end">Seek + Key Lookup: {vn(last[1])} reads</text>')
    o.append(f'<text class="ch-t ch-s" x="{X(last[0]) - 6:.1f}" y="{Y(last[2]) + 18:.1f}" text-anchor="end">Clustered Index Scan: luôn {vn(last[2])} reads</text>')
    p1 = pts[1]
    o.append(f'<text class="ch-t ch-m" x="{X(p1[0]) + 6:.1f}" y="{Y(p1[1]) + 14:.1f}">{vn(p1[0])} dòng → {vn(p1[1])} reads (~3 page/dòng)</text>')
    o.append("</svg>")
    (ASSETS / "chart-tipping.svg").write_text("\n".join(o) + "\n")


def histogram():
    """Histogram COMPARE_ID (IX_CMP_DETAIL_COMPARE): 12 bước, mỗi bước là một giá trị (EQ_ROWS)."""
    txt = (HERE / "out/13_statistics.out").read_text()
    sec = txt.split("### 13h")[1].split("###")[0]
    steps = []
    for line in sec.splitlines():
        m = re.match(r"^\s*(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+(\d+)\s*$", line)
        if m:
            steps.append((int(m.group(1)), int(m.group(2)), float(m.group(3)), float(m.group(4))))
    total = sum(s[3] + s[2] for s in steps)
    W, Hh = 760, 400
    L, R, T, B = 70, 20, 70, 80
    ymin, ymax = 0, math.log10(1000000)
    Y = lambda v: Hh - B - (math.log10(max(v, 1)) - ymin) / (ymax - ymin) * (Hh - T - B)
    bw = (W - L - R) / len(steps)
    r13 = {x["label"]: x for x in json.loads((HERE / "results/13_statistics.json").read_text())}
    density = [o for o in r13["13n"]["plans"][0]["ops"] if "Scan" in o["physical"] or "Seek" in o["physical"]][0]["est_rows"]
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {Hh}" role="img" aria-labelledby="chhist">',
         f'<title id="chhist">Histogram COMPARE_ID: {len(steps)} bước, 4 tới 500.000 dòng mỗi giá trị; ước khi không biết giá trị {vn(density)}</title>',
         f"<style>{STYLE}</style>", f'<rect class="ch-bg" width="{W}" height="{Hh}" rx="8"/>',
         f'<text class="ch-t ch-h" x="16" y="24">Histogram IX_CMP_DETAIL_COMPARE: {len(steps)} bước = {len(steps)} lần đối soát, {vn(total)} dòng</text>',
         f'<text class="ch-t ch-s" x="16" y="42">mỗi cột = EQ_ROWS của một RANGE_HI_KEY (thang log). Vạch đỏ: ước {vn(density)} dòng — con số optimizer dùng khi không biết giá trị (biến cục bộ, demo 13n).</text>']
    for v in [1, 10, 100, 1000, 10000, 100000, 1000000]:
        o.append(f'<line class="ch-grid" x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>')
        o.append(f'<text class="ch-t ch-m" x="{L - 6}" y="{Y(v) + 4:.1f}" text-anchor="end">{vn(v)}</text>')
    for i, s in enumerate(steps):
        x = L + i * bw
        cls = "ch-hot" if s[1] in (752, 760) else "ch-bar"
        o.append(f'<rect class="{cls}" x="{x + 6:.1f}" y="{Y(s[3]):.1f}" width="{bw - 12:.1f}" height="{Hh - B - Y(s[3]):.1f}"/>')
        o.append(f'<text class="ch-t ch-m" x="{x + bw / 2:.1f}" y="{Y(s[3]) - 5:.1f}" text-anchor="middle">{vn(s[3])}</text>')
        o.append(f'<text class="ch-t ch-m" x="{x + bw / 2:.1f}" y="{Hh - B + 16}" text-anchor="middle">{s[1]}</text>')
    o.append(f'<line class="ch-line-crash" x1="{L}" x2="{W - R}" y1="{Y(density):.1f}" y2="{Y(density):.1f}"/>')
    o.append(f'<text class="ch-t ch-s" x="{L}" y="{Hh - B + 36}">trục ngang: COMPARE_ID (RANGE_HI_KEY). Biết giá trị lúc biên dịch (752) → ước đúng 4; biến cục bộ (không biết giá trị) → ước theo density (13n);</text>')
    o.append(f'<text class="ch-t ch-s" x="{L}" y="{Hh - B + 52}">plan biên dịch cho 752 rồi dùng lại cho 760 (500.000 dòng) → 1,5 triệu logical reads (demo 13k, 14r).</text>')
    o.append("</svg>")
    (ASSETS / "chart-histogram.svg").write_text("\n".join(o) + "\n")


if __name__ == "__main__":
    tipping()
    histogram()
    print("đã vẽ chart-tipping.svg, chart-histogram.svg")
