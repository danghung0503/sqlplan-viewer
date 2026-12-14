#!/usr/bin/env python3
"""Sơ đồ khái niệm cho bài giảng (SVG tự chứa style, dùng biến màu của lesson.css).

  python3 concepts.py      -> ../assets/fig-*.svg

Con số trên hình lấy từ lần chạy lab thật trên bản sao RECONCILIATION (out/, results/).
Số page (1:16663…) đổi sau mỗi lần 00_setup.sql: hàm facts() đọc lại từ out/01. Không vẽ giá trị cột nghiệp vụ.
Màu: xanh (ok) = đường đi đúng / rẻ; gỉ sắt (comp) = cái giá phải trả thêm; đỏ (crash) = chậm tới mức sai.
"""
from html import escape
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "assets"
STYLE = """
.c-t{font-family:var(--font-ui,"Be Vietnam Pro",system-ui,sans-serif);fill:var(--ink,#17201c);font-size:12px}
.c-b{font-weight:600;font-size:13px}
.c-s{font-size:11px;fill:var(--muted,#57635d)}
.c-m{font-family:var(--font-mono,"JetBrains Mono",Menlo,monospace);font-size:10.5px}
.c-box{fill:var(--paper,#f4f6f3);stroke:var(--rule,#d6dcd8);stroke-width:1.5}
.c-ok{fill:var(--accent-soft,#dcebe5);stroke:var(--accent,#146b55);stroke-width:1.5}
.c-comp{fill:var(--comp-soft,#f3e3d8);stroke:var(--comp,#a24a1c);stroke-width:1.5}
.c-crash{fill:var(--crash-soft,#f6dedf);stroke:var(--crash,#be2a31);stroke-width:1.5}
.c-ln{stroke:var(--faint,#7c8882);stroke-width:1.5;fill:none}
.c-lok{stroke:var(--accent,#146b55);stroke-width:2.5;fill:none}
.c-lcomp{stroke:var(--comp,#a24a1c);stroke-width:2;fill:none;stroke-dasharray:6 4}
.c-lcrash{stroke:var(--crash,#be2a31);stroke-width:2;fill:none}
.c-fok{fill:var(--accent,#146b55)}
.c-fcomp{fill:var(--comp,#a24a1c)}
.c-fcrash{fill:var(--crash,#be2a31)}
.c-ffaint{fill:var(--faint,#7c8882)}
.c-tok{fill:var(--accent,#146b55)}
.c-tcomp{fill:var(--comp,#a24a1c)}
.c-tcrash{fill:var(--crash,#be2a31)}
.c-bg{fill:var(--surface,#ffffff)}
"""


HERE = Path(__file__).resolve().parent


class Fig:
    def __init__(self, name, h, title, w=760):
        self.name, self.w, self.h = name, w, h
        self.o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" role="img" aria-labelledby="{name}-t">',
                  f'<title id="{name}-t">{escape(title)}</title>', f"<style>{STYLE}</style>", "<defs>"]
        for k, cls in (("ok", "c-fok"), ("comp", "c-fcomp"), ("crash", "c-fcrash"), ("faint", "c-ffaint")):
            self.o.append(f'<marker id="{name}-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="{cls}"/></marker>')
        self.o.append("</defs>")
        self.o.append(f'<rect class="c-bg" width="{w}" height="{h}" rx="8"/>')

    def box(self, x, y, w, h, cls="c-box", rx=6):
        self.o.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/>')

    def text(self, x, y, s, cls="", anchor="start"):
        self.o.append(f'<text class="c-t {cls}" x="{x}" y="{y}" text-anchor="{anchor}">{escape(str(s))}</text>')

    def lines(self, x, y, items, cls="", dy=15, anchor="start"):
        for i, s in enumerate(items):
            self.text(x, y + i * dy, s, cls, anchor)

    def arrow(self, d, kind="faint", cls=None):
        cls = cls or {"ok": "c-lok", "comp": "c-lcomp", "crash": "c-lcrash", "faint": "c-ln"}[kind]
        self.o.append(f'<path class="{cls}" d="{d}" marker-end="url(#{self.name}-{kind})"/>')

    def line(self, d, cls="c-ln"):
        self.o.append(f'<path class="{cls}" d="{d}"/>')

    def save(self):
        self.o.append("</svg>")
        (ASSETS / f"{self.name}.svg").write_text("\n".join(self.o) + "\n")


import json
import re

_RES = {}


def R(label):
    """Một mục trong results/*.json theo nhãn (01e, 09a…)."""
    if not _RES:
        for p in sorted((HERE / "results").glob("*.json")):
            for s in json.loads(p.read_text()):
                _RES[s["label"]] = s
    return _RES[label]


def reads(label, table=None):
    t = R(label)["tables"]
    if table:
        return next(v["logical_reads"] for k, v in t.items() if k.endswith(table))
    return sum(v["logical_reads"] for k, v in t.items())


def el(label):
    return R(label)["times"][0]["elapsed_ms"]


def cpu(label):
    return R(label)["times"][0]["cpu_ms"]


def op(label, name):
    return next(o for o in R(label)["plans"][0]["ops"] if o["physical"] == name)


def vn(n):
    return f"{round(n):,}".replace(",", ".")


def section(txt, label):
    return txt.split(f"### {label} ")[1].split("###")[0]


def facts():
    """Số page / offset thật đọc từ out/01 (đổi sau mỗi lần sao dữ liệu)."""
    o1 = (HERE / "out/01_btree_structure.out").read_text()
    F = {"levels": {}}
    for ln in section(o1, "01b").splitlines():
        p = ln.split()
        if len(p) == 8 and p[2].isdigit():
            F["levels"][(p[0], p[1], int(p[2]))] = (int(p[3]), int(p[4]), float(p[5]))
    m = re.search(r"^\s*(\d+)\s+2\s+INDEX_PAGE\s+(\d+)\s+(\d+)", section(o1, "01c"), re.M)
    F["root"], F["root_entries"], F["root_free"] = m.group(1), int(m.group(2)), int(m.group(3))
    F["leaves"] = [ln.split() for ln in section(o1, "01d").splitlines() if re.match(r"^\s*\d+\s+\d+\s+\d+\s+\d+\s*$", ln)]

    def state(label, tag):
        sec = section(o1, label)
        head, slots = None, []
        for ln in sec.splitlines():
            p = ln.split()
            if not p or p[0] != tag:
                continue
            if p[1].startswith("("):
                head = dict(zip(["page", "prev", "next", "level", "slotCnt", "ghost", "freeCnt", "freeData"], p[1:9]))
            else:
                slots.append([int(x) if x.isdigit() else x for x in p[1:]])
        return head, slots
    F["real"] = state("01p", "real")
    F["g0"] = state("01g0", "g0_before")
    F["g1"] = state("01g1", "g1_deleted_open_tran")
    F["g2"] = state("01g2", "g2_rolled_back")
    F["g3"] = state("01g3", "g3_committed")
    F["g4"] = state("01g4", "g4_after_cleanup")
    F["g5"] = state("01g5", "g5_after_insert")
    F["h0"] = state("01h0", "h0_before")
    F["h1"] = state("01h1", "h1_deleted")
    F["g_keys"] = re.search(r"DETAIL_ID ([\d,]+)", o1.split("### 01g0")[1].splitlines()[0]).group(1)
    F["g_wait"] = re.search(r"### 01g4 \| sau ghost cleanup \(cho (\d+) s\)", o1).group(1)
    o4 = (HERE / "out/04_include_heap.out").read_text()
    F["rids"] = re.findall(r"^\s*(\d+)\s+\((\d+:\d+:\d+)\)\s*$", section(o4, "04r"), re.M)
    F["sizes"] = {p[0]: (int(p[2]), float(p[3])) for p in (ln.split() for ln in section(o4, "04s").splitlines()) if len(p) == 4}
    return F


# ---------------------------------------------------------------- Phần 1: page
def fig_page():
    """Bản đồ byte của một page (ví dụ minh hoạ theo yêu cầu: 30, 52 rồi chèn 45)."""
    f = Fig("fig-page", 400, "Bản đồ byte của một page 8 KB: header 96 byte, dòng ghi xuôi theo thứ tự chèn, slot array mọc ngược từ cuối page giữ thứ tự key")
    f.text(16, 24, "Một page 8 KB (8.192 byte) nhìn theo byte — hình minh hoạ, không theo tỉ lệ", "c-b")
    y, h = 70, 64
    segs = [(0, 96, 20, 110, "c-comp", ["PAGE HEADER", "96 byte"]),
            (96, 180, 130, 100, "c-ok", ["OrderId 30", "Alice · 84 B"]),
            (180, 260, 230, 100, "c-ok", ["OrderId 52", "Emma · 80 B"]),
            (260, 350, 330, 100, "c-ok", ["OrderId 45", "John · 90 B", "(mới chèn)"]),
            (350, 8186, 430, 200, "c-box", ["VÙNG TRỐNG", "→  hai đầu mọc dần vào giữa  ←"])]
    for a, b, x, w, cls, lab in segs:
        f.box(x, y, w, h, cls, 2)
        for i, s in enumerate(lab):
            f.text(x + w / 2, y + 22 + i * 15, s, "c-s" if i else "c-b", "middle")
        f.text(x, y - 8, str(a), "c-m")
    # slot array: 3 ô, Slot[0] sát cuối page
    slots = [(2, 180, "Slot[2]=180"), (1, 260, "Slot[1]=260"), (0, 96, "Slot[0]=96")]
    xs = [630, 673, 716]
    for (k, off, lab), x in zip(slots, xs):
        f.box(x, y, 40, h, "c-comp", 2)
        f.text(x + 20, y + 22, f"[{k}]", "c-m", "middle")
        f.text(x + 20, y + 38, str(off), "c-b", "middle")
    f.text(630, y - 8, "8186", "c-m")
    f.text(756, y - 8, "8192", "c-m", "end")
    f.text(744, 48, "slot array: 2 B/slot, mọc ngược từ byte 8192 ←", "c-s", "end")
    # mũi tên slot -> dòng
    targets = {96: 180, 260: 380, 180: 280}
    for (k, off, lab), x in zip(slots, xs):
        tx = targets[off]
        dy = 150 + k * 22
        f.arrow(f"M{x + 20},{y + h} L{x + 20},{dy} L{tx},{dy} L{tx},{y + h + 2}", "ok" if k != 1 else "comp")
        f.text(530, dy - 4, f"Slot[{k}] → byte {off} → key {[30, 45, 52][k]}", "c-s", "middle")
    # thứ tự
    f.box(20, 236, 350, 70, "c-box")
    f.lines(32, 256, ["Thứ tự vật lý (theo byte, = thứ tự chèn):", "30 → 52 → 45"], "c-s", 20)
    f.box(390, 236, 350, 70, "c-ok")
    f.lines(402, 256, ["Thứ tự logic (đọc theo Slot[0], [1], [2]):", "30 → 45 → 52  = thứ tự key"], "c-s", 20)
    # prev / next
    f.box(20, 324, 150, 50, "c-box")
    f.text(95, 354, "page 501", "c-b", "middle")
    f.box(305, 324, 150, 50, "c-ok")
    f.text(380, 346, "page 502", "c-b", "middle")
    f.text(380, 362, "Prev = 501 · Next = 503", "c-m", "middle")
    f.box(590, 324, 150, 50, "c-box")
    f.text(665, 354, "page 503", "c-b", "middle")
    f.arrow("M305,342 L172,342", "faint")
    f.arrow("M172,358 L303,358", "faint")
    f.arrow("M455,342 L588,342", "faint")
    f.arrow("M588,358 L457,358", "faint")
    f.text(380, 392, "Prev/Next trong header nối các page cùng tầng thành danh sách liên kết đôi → range scan đi dọc leaf level", "c-s", "middle")
    f.save()


def fig_slot_search():
    f = Fig("fig-slot-search", 318, "Slot cố định 2 byte cho phép nhảy thẳng tới dòng thứ k và tìm nhị phân trong page dù dòng dài ngắn khác nhau")
    f.text(16, 24, "1 · Dòng dài ngắn khác nhau, nhưng slot thì luôn 2 byte → tìm nhị phân được", "c-b")
    rows = [(96, 50, 30), (146, 220, 45), (366, 120, 52), (486, 80, 61), (566, 160, 77)]
    x = 20
    for off, ln, key in rows:
        w = 70 + ln * 0.5
        f.box(x, 46, w - 3, 40, "c-ok", 2)
        f.text(x + 4, 62, f"key {key}", "c-m")
        f.text(x + 4, 78, f"@{off} · {ln} B", "c-s")
        x += w
    f.text(20, 104, "Không thể tính “dòng thứ k bắt đầu ở byte nào” từ đầu page: phải biết độ dài mọi dòng trước nó.", "c-s")
    # slot array
    f.text(20, 136, "Slot array ở cuối page: offset dòng thứ k nằm ở byte 8192 − 2·(k+1)", "c-b")
    for k in range(5):
        x = 652 - k * 88
        cls = "c-comp" if k in (2, 3) else "c-box"
        f.box(x, 150, 84, 46, cls, 3)
        f.text(x + 42, 168, f"Slot[{k}] @{8192 - 2 * (k + 1)}", "c-s", "middle")
        f.text(x + 42, 186, f"→ byte {rows[k][0]}", "c-s", "middle")
    f.box(20, 150, 270, 46, "c-box")
    f.lines(30, 168, ["đọc 2 byte ở 8186 → 366 → nhảy tới byte 366,", "không cần đi qua dòng 0 và 1"], "c-s", 16)
    f.box(20, 212, 720, 92, "c-ok")
    f.lines(32, 232, ["Slot chỉ chứa offset; key nằm trong dòng. Tìm key 61 (slot xếp theo thứ tự key của dòng nó trỏ tới):",
                      "bước 1: Slot[2] → offset 366 → nhảy tới byte 366 → đọc key trong dòng = 52 < 61 → bỏ nửa trái;",
                      "bước 2: Slot[3] → offset 486 → đọc key trong dòng = 61 → thấy. 2 lần so thay vì đi lần lượt.",
                      "Page lá thật có 25 slot: ≤ 5 lần so, cả trong một page đã nằm trong RAM."], "c-s", 18)
    f.save()


def fig_slot_insert():
    f = Fig("fig-slot-insert", 270, "Chèn key 45 vào giữa 30 và 52: ghi dòng vào chỗ trống kế tiếp, chỉ chèn một slot 2 byte, không dời byte dữ liệu nào")
    f.text(16, 24, "2 · Đổi thứ tự logic mà không dời dữ liệu: chèn 45 vào giữa 30 và 52", "c-b")
    for col, x, title, slots, new in [(0, 20, "Trước", [("Slot[0]", 96, 30), ("Slot[1]", 180, 52)], False),
                                      (1, 390, "Sau khi chèn 45", [("Slot[0]", 96, 30), ("Slot[1]", 260, 45), ("Slot[2]", 180, 52)], True)]:
        f.box(x, 40, 350, 210, "c-box")
        f.text(x + 12, 60, title, "c-b")
        f.box(x + 12, 72, 80, 34, "c-ok", 2)
        f.text(x + 52, 93, "30 @96", "c-m", "middle")
        f.box(x + 96, 72, 80, 34, "c-ok", 2)
        f.text(x + 136, 93, "52 @180", "c-m", "middle")
        if new:
            f.box(x + 180, 72, 80, 34, "c-comp", 2)
            f.text(x + 220, 93, "45 @260", "c-m", "middle")
        f.text(x + 12, 124, "vùng dữ liệu (ghi xuôi)", "c-s")
        for i, (nm, off, key) in enumerate(slots):
            cls = "c-comp" if new and key == 45 else "c-box"
            f.box(x + 12 + i * 110, 140, 100, 36, cls, 3)
            f.text(x + 62 + i * 110, 156, f"{nm} = {off}", "c-m", "middle")
            f.text(x + 62 + i * 110, 170, f"key {key}", "c-s", "middle")
        f.text(x + 12, 194, "slot array (theo thứ tự key)", "c-s")
        f.text(x + 12, 226, "đọc theo slot: " + " → ".join(str(k) for _, _, k in slots), "c-b")
    f.arrow("M372,145 L388,145", "ok")
    f.save()


def fig_slot_delete(F):
    g0, g1, g3, g4, g5, h1 = (F[k][0] for k in ("g0", "g1", "g3", "g4", "g5", "h1"))
    f = Fig("fig-slot-delete", 420, "Xoá trong một page thật: DELETE để lại ghost record, ghost cleanup giải phóng slot, compaction dồn dòng khi chỗ trống không liền; heap để lại slot rỗng")
    f.text(16, 24, f"3 · Xoá và dọn chỗ — đo trên page {g0['page']} của bản sao (xoá DETAIL_ID {F['g_keys']})", "c-b")
    cols = [("Trước khi xoá", g0, "c-box", ["25 dòng sống,", "slot 0–24"]),
            ("DELETE (ghost)", g1, "c-comp", ["dòng còn nguyên,", "chỉ gắn cờ ghost;", "slot giữ nguyên"]),
            (f"ghost cleanup ~{F['g_wait']} s", g4, "c-ok", ["tiến trình nền bỏ", "3 slot; dòng không", "dời → lỗ rời rạc"]),
            ("chèn 524 B", g5, "c-crash", ["chỗ liền ở cuối", "chỉ ~174 B → compact:", "dồn dòng, sửa offset"])]
    for i, (title, st, cls, notes) in enumerate(cols):
        x = 20 + i * 182
        f.box(x, 44, 172, 196, cls)
        f.text(x + 10, 64, title, "c-b")
        kv = [("m_slotCnt", st["slotCnt"]), ("m_ghostRecCnt", st["ghost"]), ("m_freeCnt", st["freeCnt"]), ("m_freeData", st["freeData"])]
        for j, (k, v) in enumerate(kv):
            f.text(x + 10, 92 + j * 20, k, "c-m")
            f.text(x + 162, 92 + j * 20, v, "c-b", "end")
        f.lines(x + 10, 184, notes, "c-s", 16)
        if i:
            f.arrow(f"M{x - 9},160 L{x - 1},160", "faint")
    f.lines(20, 262, ["m_freeCnt: tổng byte trống (kể cả lỗ); m_freeData: byte đầu tiên còn trống liền tới slot array.",
                      f"Ngay sau COMMIT: m_slotCnt {g3['slotCnt']}, m_ghostRecCnt {g3['ghost']} — dọn ghost là việc nền. ROLLBACK (01g2): 3 dòng quay lại đúng slot 5/10/15",
                      "nhưng được ghi ở offset mới cuối page, các dòng khác dồn lại — slot array vẫn giữ đúng thứ tự key."], "c-s", 18)
    f.box(20, 322, 720, 86, "c-box")
    f.text(32, 342, "Heap (bảng không clustered index) — xoá slot 3 trên bản sao heap:", "c-b")
    f.lines(32, 362, [f"m_slotCnt vẫn {h1['slotCnt']}, m_ghostRecCnt {h1['ghost']}, m_freeCnt {F['h0'][0]['freeCnt']} → {h1['freeCnt']}: slot 3 thành ô rỗng (offset 0), các slot khác giữ số cũ",
                      "vì RID = (file:page:slot) của dòng khác đang được index trỏ tới — đánh lại số slot sẽ làm sai mọi RID.",
                      "Page heap cũng không có Prev/Next: m_prevPage = (0:0)."], "c-s", 17)
    f.save()


def fig_page_real(F):
    head, slots = F["real"]
    f = Fig("fig-page-real", 310, f"Page lá thật {head['page']} của recon.TRANSACTION_COMPARE_DETAIL: 25 dòng 314–318 byte, 172 byte trống, slot array 50 byte")
    f.text(16, 24, f"Trên dữ liệu thật: page lá {head['page']} của PK_TRANSACTION_COMPARE_DETAIL (DBCC PAGE)", "c-b")
    X = lambda b: 20 + b / 8192 * 720
    y, h = 64, 56
    f.box(X(0), y, X(96) - X(0), h, "c-comp", 1)
    for s in slots:
        slot, off, ln = s[0], s[1], s[2]
        f.box(X(off), y, X(off + ln) - X(off) - 0.6, h, "c-ok", 1)
        if slot % 4 == 0 and slot < 24:
            f.text(X(off) + 2, y + h + 14, f"{s[4]}", "c-m")
    free0 = int(head["freeData"])
    slot_start = 8192 - 2 * int(head["slotCnt"])
    f.box(X(free0), y, X(slot_start) - X(free0), h, "c-box", 1)
    f.box(X(slot_start), y, X(8192) - X(slot_start), h, "c-comp", 1)
    f.text(X(0), y - 8, "0", "c-m")
    f.text(X(96), y - 8, "96", "c-m")
    f.text(X(free0), y + h + 14, str(free0), "c-m", "end")
    f.line(f"M{X(free0)},{y + h} L{X(free0)},{y + h + 4}")
    f.box(560, 130, 180, 22, "c-box", 3)
    f.text(650, 145, f"{head['freeCnt']} B trống · {2 * int(head['slotCnt'])} B slot", "c-s", "middle")
    f.line(f"M{X(free0) + 6},{y + h} L650,130")
    f.text(X(8192), y - 8, "8192", "c-m", "end")
    f.text(20, y + h + 50, "số dưới cột: DETAIL_ID của slot 0, 4, 8…; dòng liền nhau từ byte 96 theo thứ tự key (page dựng bằng CREATE INDEX)", "c-s")
    kv = [("m_pageId", head["page"]), ("m_prevPage", head["prev"]), ("m_nextPage", head["next"]), ("m_level", head["level"] + " (lá)"),
          ("m_slotCnt", head["slotCnt"]), ("m_freeCnt", head["freeCnt"] + " byte"), ("m_freeData", head["freeData"]), ("m_ghostRecCnt", head["ghost"])]
    for i, (k, v) in enumerate(kv):
        x = 20 + (i % 4) * 182
        yy = 186 + (i // 4) * 44
        f.box(x, yy, 172, 36, "c-box", 4)
        f.text(x + 10, yy + 23, k, "c-m")
        f.text(x + 162, yy + 23, v, "c-b", "end")
    first = slots[:3]
    f.text(20, 292, f"Slot[0] = {first[0][1]}, Slot[1] = {first[1][1]}, Slot[2] = {first[2][1]} … mỗi dòng 314–318 B (TAG nvarchar ~220 B); 96 + Σ dòng + {head['freeCnt']} + {2 * int(head['slotCnt'])} = 8.192", "c-s")
    f.save()


def fig_extent(F):
    leaf = F["levels"][("TRANSACTION_COMPARE_DETAIL", "PK_TRANSACTION_COMPARE_DETAIL", 0)][0]
    f = Fig("fig-extent", 220, "Extent = 8 page liền nhau (64 KB); trang IAM ghi extent nào thuộc index nào")
    f.text(16, 24, "Page gom thành extent; IAM cho biết extent nào thuộc index nào", "c-b")
    for e in range(3):
        x = 20 + e * 170
        for p in range(8):
            f.box(x + (p % 4) * 38, 44 + (p // 4) * 38, 34, 34, "c-ok" if e < 2 else "c-box", 3)
        f.text(x + 76, 136, f"extent {e}: 8 page = 64 KB", "c-s", "middle")
    f.box(540, 44, 200, 76, "c-comp")
    f.lines(552, 64, ["IAM page: bitmap extent", "extent 0 ✓  extent 1 ✓  extent 2 ✗", "→ thuộc PK_TRANSACTION_…"], "c-m", 18)
    f.lines(20, 166, [f"Leaf level PK_TRANSACTION_COMPARE_DETAIL: {vn(leaf)} page ≈ {vn(leaf / 8)} extent ≈ {vn(leaf * 8 / 1024)} MB.",
                      "Scan theo thứ tự cấp phát đọc từng extent 64 KB (read-ahead); seek thì vẫn đi theo B-tree từng page."], "c-s", 18)
    f.save()


def fig_btree(F):
    L = F["levels"]
    k = ("TRANSACTION_COMPARE_DETAIL", "PK_TRANSACTION_COMPARE_DETAIL")
    n1, n0, rows = L[k + (1,)][0], L[k + (0,)][0], L[k + (0,)][1]
    head = F["real"][0]
    f = Fig("fig-btree", 420, f"B-tree thật của PK_TRANSACTION_COMPARE_DETAIL: 1 root, {n1} page trung gian, {n0} page lá; tìm DETAIL_ID 1000 đọc 3 page")
    f.text(16, 24, "PK_TRANSACTION_COMPARE_DETAIL (clustered, key DETAIL_ID): cây 3 tầng thật, tìm DETAIL_ID = 1000", "c-b")
    f.box(230, 44, 300, 58, "c-ok")
    f.text(380, 64, f"root · page {F['root']} · tầng 2", "c-b", "middle")
    f.text(380, 82, f"{F['root_entries']} mục (key đầu + page con), trống {vn(F['root_free'])} B", "c-m", "middle")
    f.text(380, 97, "1000 → mục đầu tiên", "c-s c-tok", "middle")
    xs = [40, 220, 400, 580]
    labs = [("page trung gian #1", "~467 mục", "c-ok"), ("page trung gian #2", "~467 mục", "c-box"), ("…", f"{n1} page tầng 1", "c-box"), ("page trung gian #55", "mục cuối", "c-box")]
    for (a, b, cls), x in zip(labs, xs):
        f.box(x, 140, 150, 50, cls)
        f.text(x + 75, 160, a, "c-b", "middle")
        f.text(x + 75, 178, b, "c-m", "middle")
        f.arrow(f"M380,102 L{x + 75},138", "ok" if cls == "c-ok" else "faint")
    lv = F["leaves"]
    leaves = [(lv[0][0], f"{lv[0][1]}–{lv[0][2]}", "c-box"), (lv[1][0], f"{lv[1][1]}–{lv[1][2]}", "c-box"),
              ("…", "", "c-box"), (head["page"].strip("()").split(":")[1], "992–1016", "c-ok"), ("…", "", "c-box"), ("cuối", f"{vn(n0)} page", "c-box")]
    lx = [20, 140, 260, 380, 500, 620]
    for (pg, rng, cls), x in zip(leaves, lx):
        f.box(x, 240, 112, 66, cls)
        f.text(x + 56, 260, "…" if pg == "…" else f"page {pg}", "c-b", "middle")
        f.text(x + 56, 278, f"DETAIL_ID {rng}" if rng and pg != "cuối" else rng, "c-m", "middle")
        f.text(x + 56, 294, "~24 dòng" if pg not in ("…", "cuối") else "", "c-s", "middle")
    f.arrow("M115,190 L436,238", "ok")
    for x in lx[:-1]:
        f.arrow(f"M{x + 112},300 L{x + 120},300", "faint")
    f.text(380, 330, "leaf level: Prev/Next nối các page theo thứ tự key — scan và range seek đi dọc hàng này", "c-s", "middle")
    f.box(20, 346, 720, 60, "c-box")
    f.lines(32, 366, [f"Seek DETAIL_ID = 1000: root → 1 page trung gian → page lá = 3 logical reads (01e). {vn(rows)} dòng, {vn(n0)} page lá,",
                      f"index_depth = 3. Bảng NAPAS 2.963.123 dòng cũng chỉ sâu 3 tầng (193 page trung gian)."], "c-s", 18)
    f.save()


def fig_btree_capacity(F):
    L = F["levels"]
    k = ("TRANSACTION_COMPARE_DETAIL", "PK_TRANSACTION_COMPARE_DETAIL")
    n1, n0, rows = L[k + (1,)][0], L[k + (0,)][0], L[k + (0,)][1]
    per_leaf = rows / n0
    fan = 8096 // (15 + 2)
    f = Fig("fig-btree-capacity", 300, "Một mục trên intermediate level chỉ 15 byte nên mỗi index page trỏ được ~476 page con; 3 tầng đủ cho hàng triệu dòng")
    f.text(16, 24, "Vì sao cây chỉ sâu 3 tầng: fan-out của index page", "c-b")
    f.box(20, 44, 340, 110, "c-box")
    f.lines(32, 64, ["mục intermediate level = key BIGINT 8 B + page id 6 B",
                     "+ 1 B header = 15 B (đo: avg_record_size 15,0)",
                     f"8.096 B dữ liệu / (15 + 2 B slot) ≈ {fan} mục / page",
                     f"đo được: {vn(n0)} lá / {n1} page = {round(n0 / n1)} mục / page"], "c-s", 22)
    f.box(380, 44, 360, 110, "c-box")
    f.lines(392, 64, [f"page lá: {vn(rows)} dòng / {vn(n0)} page",
                      f"= {str(round(per_leaf, 1)).replace('.', ',')} dòng / page (dòng ~324 B)",
                      "dòng rộng → ít dòng/page → nhiều page lá"], "c-s", 22)
    caps = [(2, fan * per_leaf), (3, fan * fan * per_leaf), (4, fan ** 3 * per_leaf)]
    for i, (d, c) in enumerate(caps):
        x = 20 + i * 245
        f.box(x, 170, 230, 70, "c-ok" if d == 3 else "c-box")
        f.text(x + 115, 194, f"{d} tầng", "c-b", "middle")
        f.text(x + 115, 216, f"≈ {vn(c)} dòng", "c-m", "middle")
    f.text(20, 270, f"→ 620.004 dòng (và cả 2.963.123 dòng NAPAS) nằm gọn trong 3 tầng: mọi seek theo key = 3 logical reads.", "c-s")
    f.save()


def fig_seek_scan():
    f = Fig("fig-seek-scan", 250, "Seek đi từ root xuống một page lá; scan đọc lần lượt mọi page lá")
    f.text(16, 24, "Seek vs Scan trên recon.TRANSACTION_COMPARE_DETAIL (620.004 dòng)", "c-b")
    f.box(20, 44, 350, 190, "c-ok")
    f.text(195, 64, "Clustered Index Seek (02a)", "c-b", "middle")
    for i, (y, w) in enumerate([(84, 80), (124, 120), (164, 200)]):
        f.box(195 - w / 2, y, w, 26, "c-box", 3)
        f.text(195, y + 17, ["root", "tầng 1", "page lá chứa 1000"][i], "c-m", "middle")
        if i:
            f.arrow(f"M195,{y - 14} L195,{y - 2}", "ok")
    f.text(195, 216, f"WHERE DETAIL_ID = 1000 → {reads('02a')} logical reads", "c-s", "middle")
    f.box(390, 44, 350, 190, "c-comp")
    f.text(565, 64, "Clustered Index Scan (02b, 03t_*_scan)", "c-b", "middle")
    for j in range(14):
        f.box(404 + j * 23.5, 120, 20, 30, "c-box", 2)
    f.arrow("M404,165 L726,165", "comp")
    f.text(565, 104, "đọc mọi page lá theo chuỗi Next", "c-s", "middle")
    f.text(565, 196, f"lọc ORG_TRANS_DATE (chưa có index) → {vn(reads('03t_10_scan'))} reads", "c-s", "middle")
    f.text(565, 214, f"(bản parallel 02b: {vn(reads('02b'))} reads, 16 thread)", "c-s", "middle")
    f.save()


def fig_nc_lookup():
    f = Fig("fig-nc-lookup", 360, "Non-clustered index IX_CMP_DETAIL_ORG_FT chứa ORG_FT và DETAIL_ID; cột khác phải Key Lookup xuống clustered index")
    f.text(16, 24, "IX_CMP_DETAIL_ORG_FT (ORG_FT): tìm theo mã FT rồi quay về bảng lấy cột còn thiếu", "c-b")
    f.box(20, 44, 330, 230, "c-box")
    f.text(185, 64, "non-clustered: leaf level sắp theo ORG_FT", "c-b", "middle")
    for i in range(5):
        cls = "c-ok" if i == 2 else "c-box"
        f.box(36, 78 + i * 34, 298, 28, cls, 3)
        f.text(46, 97 + i * 34, f"FT26…{['***01', '***07', '*** (= @ft)', '***12', '***19'][i]}", "c-m")
        f.text(324, 97 + i * 34, f"DETAIL_ID {[51, 8820, 1000, 40211, 777][i]}" if i == 2 else "DETAIL_ID …", "c-m", "end")
    f.text(185, 262, "key + DETAIL_ID (clustered key = pointer)", "c-s", "middle")
    f.box(410, 44, 330, 230, "c-box")
    f.text(575, 64, "clustered PK_TRANSACTION_COMPARE_DETAIL", "c-b", "middle")
    f.box(500, 80, 150, 26, "c-box", 3)
    f.text(575, 97, "root", "c-m", "middle")
    f.box(500, 118, 150, 26, "c-box", 3)
    f.text(575, 135, "tầng 1", "c-m", "middle")
    f.box(430, 160, 290, 60, "c-comp", 3)
    f.lines(440, 180, ["page lá: dòng đầy đủ 12 cột", "ORG_TRANS_AMOUNT, ORG_TRANS_DATE, TAG…"], "c-m", 18)
    f.arrow("M334,163 C380,163 380,93 498,93", "comp")
    f.text(380, 236, "Key Lookup: seek lại B-tree clustered (3 page)", "c-s c-tcomp", "middle")
    f.box(20, 288, 720, 56, "c-box")
    f.lines(32, 308, [f"03b COUNT(*) / 03c chỉ DETAIL_ID: {reads('03b')} reads — index đủ. 03a / 03d thêm ORG_TRANS_AMOUNT: {reads('03a')} reads = 3 (index) + 3 (lookup).",
                      "1 dòng thì lookup rẻ; 8.000 dòng thì 8.000 × 3 page → lúc đó optimizer bỏ index và scan (tipping point)."], "c-s", 18)
    f.save()


def fig_include(F):
    sz = F["sizes"]
    f = Fig("fig-include", 280, "INCLUDE thêm cột vào leaf level của index; IX_COMPARE_STATUS_PAGE to hơn IX_CMP_DETAIL_COMPARE nhưng phục vụ trọn query phân trang")
    f.text(16, 24, "Index thật của màn hình đối soát: key để tìm + INCLUDE để khỏi quay về bảng", "c-b")
    f.box(20, 44, 340, 200, "c-comp")
    f.text(190, 64, f"IX_CMP_DETAIL_COMPARE — {vn(sz['IX_CMP_DETAIL_COMPARE'][0])} page lá", "c-b", "middle")
    f.lines(32, 90, ["key: COMPARE_ID (+ DETAIL_ID ẩn)", f"dòng lá ~{str(sz['IX_CMP_DETAIL_COMPARE'][1]).replace('.', ',')} B",
                     "trang 1, trạng thái 03, cần TRANS_STATUS…", "→ đọc lần lượt các dòng của COMPARE 760,",
                     "   mỗi dòng 1 Key Lookup để xem trạng thái",
                     f"04b: {vn(reads('04b'))} reads (1.024 lookup)"], "c-m", 20)
    f.box(400, 44, 340, 200, "c-ok")
    f.text(570, 64, f"IX_COMPARE_STATUS_PAGE — {vn(sz['IX_COMPARE_STATUS_PAGE'][0])} page lá", "c-b", "middle")
    f.lines(412, 90, ["key: COMPARE_ID, RECONCILIATION_STATUS, DETAIL_ID", "INCLUDE: TRANS_STATUS, REVERT_STATUS,",
                      "         VPB_DETAIL_ID, MERCHANT_DETAIL_ID", f"dòng lá ~{str(sz['IX_COMPARE_STATUS_PAGE'][1]).replace('.', ',')} B (INCLUDE chỉ ở leaf level)",
                      "seek tới (760, '03'), đọc 50 dòng đã theo DETAIL_ID", f"04a: {reads('04a')} reads, không lookup, không sort"], "c-m", 20)
    f.text(20, 266, f"Clustered (cả dòng ~324 B): {vn(sz['PK_TRANSACTION_COMPARE_DETAIL'][0])} page lá. Thêm 1 cột ngoài INCLUDE (ORG_TRANS_AMOUNT) → lookup quay lại (04d: {reads('04d')} reads).", "c-s")
    f.save()


def fig_heap_rid(F):
    rid = F["rids"][0]
    f = Fig("fig-heap-rid", 320, "Heap: dòng không theo thứ tự, page không nối Prev/Next; non-clustered index trỏ bằng RID file:page:slot nên RID Lookup đọc thẳng 1 page")
    f.text(16, 24, "Heap + RID: bản sao lab.cmp_heap (cùng 620.004 dòng, không clustered index)", "c-b")
    f.box(20, 44, 330, 170, "c-box")
    f.text(185, 64, "lab_ix_heap_compare (COMPARE_ID)", "c-b", "middle")
    for i, (d, r) in enumerate(F["rids"][:3]):
        f.box(36, 78 + i * 36, 298, 30, "c-ok" if i == 0 else "c-box", 3)
        f.text(46, 98 + i * 36, f"922 | RID ({r})", "c-m")
    f.text(185, 200, "pointer = RID 8 byte (file:page:slot)", "c-s", "middle")
    f.box(410, 44, 330, 170, "c-box")
    f.text(575, 64, "heap: page rời, không thứ tự key", "c-b", "middle")
    for j in range(6):
        cls = "c-comp" if j == 2 else "c-box"
        f.box(426 + j * 52, 90, 46, 60, cls, 3)
        f.text(449 + j * 52, 124, rid[1].split(":")[1] if j == 2 else "…", "c-m", "middle")
    f.text(575, 176, f"đọc thẳng page {rid[1].split(':')[1]}, slot {rid[1].split(':')[2]}: 1 page", "c-s c-tcomp", "middle")
    f.arrow("M334,93 C380,93 400,120 448,120", "comp")
    f.box(20, 228, 720, 80, "c-box")
    f.lines(32, 248, [f"1.000 dòng của COMPARE_ID 922: Key Lookup trên bảng clustered {vn(reads('04e'))} reads (≈3 page/dòng: phải đi lại B-tree);",
                      f"RID Lookup trên heap {vn(reads('04f'))} reads (≈1 page/dòng) — ít reads hơn Key Lookup.",
                      "Cái giá của heap ở chỗ khác: không có thứ tự nên mọi range/ORDER BY phải sort; UPDATE làm dòng to ra để lại forwarding pointer."], "c-s", 18)
    f.save()


def fig_selectivity():
    counts = [("00", 580201), ("01", 3401), ("02", 3401), ("03", 33001)]
    f = Fig("fig-selectivity", 330, "Phân bố RECONCILIATION_STATUS: '00' chiếm 93,6 %, '01' chỉ 0,55 %; điểm tipping của bảng này ~7.000 dòng")
    f.text(16, 24, "Selectivity: cùng một index, giá trị khác nhau → plan khác nhau", "c-b")
    import math
    L, B, T = 80, 240, 50
    Y = lambda v: B - math.log10(v) / 6 * (B - T)
    for v in [10, 100, 1000, 10000, 100000, 1000000]:
        f.line(f"M{L},{Y(v):.1f} L520,{Y(v):.1f}", "c-ln")
        f.text(L - 6, Y(v) + 4, vn(v), "c-m", "end")
    tip = 7000
    f.line(f"M{L},{Y(tip):.1f} L520,{Y(tip):.1f}", "c-lcrash")
    f.text(524, Y(tip) + 4, "tipping ~7.000 dòng (03t)", "c-s c-tcrash")
    res = {"00": ("05a", "scan"), "01": ("05b", "seek+lookup"), "02": ("05b", "seek+lookup"), "03": ("05e", "scan")}
    for i, (st, n) in enumerate(counts):
        x = L + 20 + i * 105
        cls = "c-ok" if n < tip else "c-comp"
        f.box(x, Y(n), 70, B - Y(n), cls, 2)
        f.text(x + 35, Y(n) - 6, vn(n), "c-m", "middle")
        f.text(x + 35, B + 16, f"'{st}'", "c-b", "middle")
        f.text(x + 35, B + 32, res[st][1], "c-s", "middle")
    f.lines(540, 70, [f"05a '00': scan {vn(reads('05a'))} reads", f"05a2 ép index: {vn(reads('05a2'))} reads",
                      f"05b '01': seek+lookup {vn(reads('05b'))}", f"05e '03': scan {vn(reads('05e'))}",
                      f"05c ORG_FT (gần duy nhất): {reads('05c')}"], "c-s", 20)
    f.text(20, 312, "Cột ít giá trị (trạng thái) chỉ đáng index khi query hỏi giá trị hiếm; mã giao dịch gần duy nhất thì luôn seek.", "c-s")
    f.save()


def fig_select_star():
    f = Fig("fig-select-star", 250, "SELECT * buộc lấy cột ngoài index: từ covering seek thành seek + lookup hoặc scan")
    f.text(16, 24, "Cùng điều kiện, chỉ khác danh sách cột (COMPARE_ID 931, trạng thái '01', 200 dòng)", "c-b")
    for x, title, l1, l2, cls in [
            (20, "06a · 4 cột có trong index", "IX_COMPARE_STATUS_PAGE là covering index", f"Index Seek · {reads('06a')} reads", "c-ok"),
            (390, "06b · SELECT *", "12 cột, có TAG nvarchar(max)", f"seek + 2.000 Key Lookup · {vn(reads('06b'))} reads", "c-comp")]:
        f.box(x, 44, 350, 130, cls)
        f.text(x + 16, 70, title, "c-b")
        f.text(x + 16, 104, l1, "c-m")
        f.text(x + 16, 140, l2, "c-b")
    f.arrow("M371,110 L388,110", "comp")
    f.lines(20, 200, [f"95.000 dòng (06c/06d): SELECT * phải scan cả bảng {vn(reads('06c'))} reads; chỉ cột cần → seek {vn(reads('06d'))} reads.",
                      "Optimizer chọn index hẹp IX_CMP_DETAIL_COMPARE rồi lookup cả 2.000 dòng của lần đối soát để lọc trạng thái."], "c-s", 18)
    f.save()


def fig_composite():
    f = Fig("fig-composite", 330, "Composite index (COMPARE_ID, RECONCILIATION_STATUS, DETAIL_ID): sắp theo COMPARE_ID trước; lọc chỉ trạng thái không seek được")
    f.text(16, 24, "IX_COMPARE_STATUS_PAGE: thứ tự như danh bạ (họ → tên → số)", "c-b")
    blocks = [("922", "00"), ("922", "01"), ("922", "02"), ("…", ""), ("931", "00"), ("931", "01"), ("931", "02"), ("931", "03"), ("932", "00"), ("932", "01")]
    for i, (c, s) in enumerate(blocks):
        x = 20 + i * 72
        cls = "c-ok" if (c, s) == ("931", "01") else ("c-comp" if s == "01" else "c-box")
        f.box(x, 50, 66, 44, cls, 3)
        f.text(x + 33, 68, c, "c-m", "middle")
        f.text(x + 33, 86, s and f"'{s}'", "c-m", "middle")
    f.text(20, 112, "key ở leaf level: (COMPARE_ID, STATUS, DETAIL_ID) — xanh: một range liền; gỉ: các '01' nằm rải ở mỗi COMPARE_ID", "c-s")
    rows = [("07a", "COMPARE_ID = 931 AND STATUS = '01'", "seek thẳng vào một range liền", "c-ok"),
            ("07c", "COMPARE_ID = 931", "seek cột đầu", "c-ok"),
            ("07b", "STATUS = '01' (thiếu cột đầu)", "không biết bắt đầu ở đâu → scan cả index", "c-crash"),
            ("07d", "STATUS = '01' trên index (STATUS, COMPARE_ID)", "đảo thứ tự cột → seek", "c-ok")]
    for i, (lab, cond, res, cls) in enumerate(rows):
        y = 130 + i * 44
        f.box(20, y, 720, 38, cls)
        f.text(32, y + 24, f"{lab} · {cond}", "c-m")
        f.text(728, y + 24, f"{res} · {vn(reads(lab))} reads", "c-s", "end")
    f.text(20, 318, "Quy tắc: cột dùng với = đứng trước, cột range / ORDER BY đứng sau; không có “skip scan” trong SQL Server.", "c-s")
    f.save()


# ---------------------------------------------------------------- Phần 2
def fig_optimizer():
    f = Fig("fig-optimizer", 260, "Optimizer: viết lại query, ước tính số dòng từ statistics, tính cost mỗi toán tử, chọn plan rẻ nhất, lưu vào plan cache")
    f.text(16, 24, "Từ câu SQL tới plan: optimizer dựa vào ước tính, không nhìn dữ liệu thật", "c-b")
    steps = [("Parse + bind", "tên bảng,\ncột, kiểu", "c-box"), ("Simplify", "pushdown,\ngỡ tương quan", "c-box"),
             ("Cardinality", "ước số dòng\ntừ histogram", "c-comp"), ("Cost model", "IO + CPU\nmỗi toán tử", "c-comp"),
             ("Chọn plan", "rẻ nhất trong\ncác plan đã thử", "c-ok"), ("Plan cache", "dùng lại\nlần sau", "c-box")]
    for i, (a, b, cls) in enumerate(steps):
        x = 20 + i * 122
        f.box(x, 50, 110, 90, cls)
        f.text(x + 55, 72, a, "c-b", "middle")
        for j, ln in enumerate(b.split("\n")):
            f.text(x + 55, 94 + j * 15, ln, "c-s", "middle")
        if i:
            f.arrow(f"M{x - 10},95 L{x - 2},95", "faint")
    f.box(20, 158, 720, 88, "c-box")
    f.lines(32, 178, [f"Ước sai → dễ chọn plan tệ: COMPARE_ID lấy từ header ước 5.794 dòng, thật 500.000 → {vn(reads('13m'))} reads (13m).",
                      "Cost là đơn vị trừu tượng (không phải giây); mỗi Key Lookup bị tính như một I/O ngẫu nhiên.",
                      f"Plan được cache theo câu đã parameterize: 760 dùng lại plan của 752 → {vn(reads('13k'))} reads (13k).",
                      "Việc của người tuning: index đúng, statistics đúng, rồi kiểm bằng số đo thật."], "c-s", 18)
    f.save()


def fig_sarg():
    f = Fig("fig-sarg", 300, "Điều kiện trên cột trần dùng được thứ tự của index; bọc cột trong hàm hoặc đổi kiểu cột thì phải tính cho mọi key")
    f.text(16, 24, "lab_ix_trans_date: key sắp theo ORG_TRANS_DATE. Điều kiện nào giữ được thứ tự đó?", "c-b")
    keys = ["2026-02-13 09:10", "…", "2026-07-13 00:00", "2026-07-13 …", "2026-07-13 23:59", "2026-09-01 …", "…", "2026-10-02 17:59"]
    for i, k in enumerate(keys):
        y = 44 + i * 26
        f.box(20, y, 190, 22, "c-ok" if k.startswith("2026-07-13") else "c-box", 3)
        f.text(30, y + 15, k, "c-m")
    f.box(240, 44, 500, 70, "c-ok")
    f.lines(252, 64, ["ORG_TRANS_DATE >= '2026-07-13' AND < '2026-07-14' (nửa mở)",
                      f"So trực tiếp với key → tìm nhị phân tới đầu range rồi đọc liền: {reads('08a')} reads (08a).",
                      f"CAST(cột AS DATE) là ngoại lệ được tối ưu riêng: vẫn seek, {reads('08c')} reads (08c)."], "c-s", 18)
    f.box(240, 124, 500, 70, "c-crash")
    f.lines(252, 144, ["CONVERT(VARCHAR(8), cột, 112) = '20260713'  /  YEAR(cột)=2026 AND MONTH(cột)=7",
                       f"Index sắp theo cột, không theo kết quả hàm → tính hàm cho cả 620.004 key: {vn(reads('08b'))} reads;",
                       "ước tính còn sai: 62.000 (10 %) và 51.667 dòng so với 10.000 thật."], "c-s", 18)
    f.box(240, 204, 500, 84, "c-comp")
    f.lines(252, 224, [f"ORG_FT = N'…' (JDBC gửi NVARCHAR): CONVERT_IMPLICIT lên cột VARCHAR → scan {vn(reads('08h'))} reads (08h);",
                       f"CAST tham số về VARCHAR như service đã sửa → {reads('08i')} reads (08i).",
                       f"LIKE '%hậu tố' / TAG LIKE '%kw%': {vn(reads('08g'))} / {vn(reads('08j'))} reads, {vn(el('08j'))} ms;",
                       f"full-text CONTAINS(TAG, '\"FT…*\"'): {reads('08k')} reads, {el('08k')} ms (08k)."], "c-s", 16)
    f.save()


def fig_logical_order():
    f = Fig("fig-logical-order", 300, "Thứ tự logic của câu SELECT và các toán tử trong plan 09a (trang 1 màn hình chi tiết), đọc phải sang trái")
    f.text(16, 24, "Câu lệnh viết SELECT trước, nhưng engine xử lý FROM trước", "c-b")
    steps = ["FROM / JOIN", "WHERE", "GROUP BY", "HAVING", "SELECT", "ORDER BY", "OFFSET/FETCH"]
    for i, s in enumerate(steps):
        x = 20 + i * 104
        f.box(x, 44, 94, 34, "c-ok" if i < 2 else "c-box")
        f.text(x + 47, 66, f"{i + 1}. {s}", "c-m", "middle")
        if i:
            f.arrow(f"M{x - 10},61 L{x - 2},61", "faint")
    f.text(16, 108, "Plan 09a (đọc phải → trái): mỗi toán tử ứng với một bước logic", "c-b")
    ops = [("Top", "OFFSET 0 FETCH 50"), ("Nested Loops", "LEFT JOIN Merchant"), ("Nested Loops", "LEFT JOIN VPB"),
           ("Seek PK Merchant", "50 lần"), ("Seek PK VPB", "113 lần"), ("Index Seek", "WHERE + ORDER BY")]
    for i, (o, s) in enumerate(ops):
        x = 20 + i * 122
        f.box(x, 122, 112, 50, "c-ok" if "Seek" in o else "c-box")
        f.text(x + 56, 142, o, "c-m", "middle")
        f.text(x + 56, 160, s, "c-s", "middle")
        if i:
            f.arrow(f"M{x},147 L{x - 8},147", "faint")
    f.box(20, 190, 720, 92, "c-box")
    f.lines(32, 210, ["Index Seek trên IX_COMPARE_STATUS_PAGE làm cả WHERE (COMPARE_ID = 760, STATUS = '03') lẫn ORDER BY (DETAIL_ID đã sắp):",
                      "không có Sort. Top dừng dòng chảy sau 50 dòng — các toán tử bên phải chỉ chạy tới khi đủ.",
                      f"Tổng {reads('09a')} reads, {el('09a')} ms. Trang 400 (09b) đổi hẳn plan: Hash Join + Sort chạy parallel, {vn(reads('09b'))} reads.",
                      "Đọc plan: bắt đầu từ toán tử phải-dưới, theo mũi tên sang trái; so “thực / ước” ở từng hộp."], "c-s", 18)
    f.save()


def fig_joins():
    f = Fig("fig-joins", 420, "Ba kiểu join vật lý trên join 3 phía thật: Nested Loops cho trang 50 dòng, Hash Match cho cả lần đối soát, Merge Join khi hai phía đã sắp")
    f.text(16, 24, "Chi tiết đối soát ⋈ VPB ⋈ Merchant: ba cách nối, số đo thật", "c-b")
    f.box(20, 44, 230, 300, "c-box")
    f.text(135, 64, "Nested Loops (10a)", "c-b", "middle")
    f.box(35, 80, 90, 200, "c-ok")
    f.text(80, 98, "chi tiết", "c-m", "middle")
    f.text(80, 112, "50 dòng", "c-s", "middle")
    for j in range(5):
        f.box(45, 124 + j * 28, 70, 20, "c-box", 2)
        f.arrow(f"M115,{134 + j * 28} L150,{134 + j * 28}", "ok")
    f.box(152, 120, 88, 140, "c-ok")
    f.lines(196, 170, ["seek PK", "VPB, Merchant", "× 50 lần"], "c-m", 16, "middle")
    f.lines(30, 302, ["mỗi dòng ngoài → 1 seek bên trong", f"{reads('10a')} reads, {el('10a')} ms"], "c-s", 16)
    f.box(265, 44, 230, 300, "c-box")
    f.text(380, 64, "Hash Match (10b)", "c-b", "middle")
    f.box(280, 80, 90, 40, "c-ok")
    f.text(325, 98, "chi tiết 760", "c-m", "middle")
    f.text(325, 112, "500.000 dòng", "c-s", "middle")
    f.box(385, 150, 96, 96, "c-comp")
    f.text(433, 170, "hash table", "c-m", "middle")
    for j in range(4):
        f.box(395, 178 + j * 15, 76, 11, "c-box", 2)
    f.arrow("M325,120 C325,170 365,190 383,190", "ok")
    f.text(282, 150, "1. build", "c-s c-tok")
    f.box(280, 262, 90, 40, "c-box")
    f.text(325, 280, "VPB / Merchant", "c-m", "middle")
    f.text(325, 294, "scan 616.603", "c-s", "middle")
    f.arrow("M370,280 C400,280 420,262 430,248", "comp")
    f.text(380, 318, f"{vn(reads('10b'))} reads, grant {vn(R('10b')['plans'][0]['memory_grant_kb'] / 1024)} MB", "c-s", "middle")
    f.text(380, 334, f"{el('10b')} ms (Adaptive Join chọn Hash)", "c-s", "middle")
    f.box(510, 44, 230, 300, "c-box")
    f.text(625, 64, "Merge Join (10e)", "c-b", "middle")
    for side, x, lab in ((0, 525, "VPB (PK)"), (1, 640, "lab_ix_cmp_vpb")):
        f.text(x + 40, 86, lab, "c-s", "middle")
        for j in range(6):
            f.box(x, 96 + j * 28, 82, 20, "c-ok", 2)
            f.text(x + 41, 110 + j * 28, str(j + 1), "c-m", "middle")
    for j in range(6):
        f.line(f"M607,{106 + j * 28} L640,{106 + j * 28}", "c-ln")
    f.lines(520, 290, ["hai phía đã sắp theo DETAIL_ID:", "đi một lượt như khoá kéo", f"{vn(reads('10e'))} reads, {el('10e')} ms"], "c-s", 16)
    f.box(20, 356, 720, 50, "c-box")
    f.lines(32, 376, [f"Ép LOOP JOIN cho 500.000 dòng (10c): 1 triệu seek, {vn(reads('10c'))} reads, {vn(el('10c'))} ms — gấp ~{round(el('10c') / el('10b'))} lần Hash.",
                      f"Merge không tự động nhanh hơn: cùng dữ liệu, ép Hash (10f) {el('10f')} ms so với Merge {el('10e')} ms (Merge có thêm bước so khớp nhiều-nhiều)."], "c-s", 18)
    f.save()


def fig_aggregate():
    f = Fig("fig-aggregate", 250, "Hash Aggregate gom nhóm bằng hash table; Stream Aggregate đếm trên dòng đã sắp, chỉ giữ một nhóm trong bộ nhớ")
    f.text(16, 24, "Đếm chi tiết đối soát theo trạng thái: hai cách gom nhóm", "c-b")
    f.box(20, 44, 350, 190, "c-comp")
    f.text(195, 64, "Hash Match (Aggregate) — 11a", "c-b", "middle")
    f.text(36, 88, "GROUP BY STATUS: index sắp theo COMPARE_ID trước,", "c-s")
    f.text(36, 104, "nên '00','03','01'… đến lộn xộn", "c-s")
    f.box(60, 118, 270, 60, "c-box")
    f.lines(72, 140, ["'00': 580.201   '01': 3.401", "'02': 3.401     '03': 33.001  (4 nhóm trong RAM)"], "c-m", 18)
    f.text(36, 212, f"{vn(reads('11a'))} reads, grant {vn(R('11a')['plans'][0]['memory_grant_kb'])} KB, {el('11a')} ms", "c-s")
    f.box(390, 44, 350, 190, "c-ok")
    f.text(565, 64, "Stream Aggregate — 11b", "c-b", "middle")
    f.text(406, 88, "GROUP BY COMPARE_ID, STATUS = đúng thứ tự index", "c-s")
    f.text(406, 104, "(752,'00'), (752,'01'), … (760,'00') …", "c-m")
    f.box(430, 118, 270, 60, "c-box")
    f.lines(442, 140, ["giữ 1 bộ đếm; key đổi → xuất nhóm,", "đặt lại bộ đếm — không cần RAM"], "c-m", 18)
    f.text(406, 212, f"{vn(reads('11b'))} reads, grant 0, 44 nhóm, {el('11b')} ms", "c-s")
    f.save()


def fig_correlated():
    s, c = "12a", "12c"
    spool = op(s, "Row Count Spool")
    f = Fig("fig-correlated", 330, "Subquery tương quan chạy lại phần bên trong theo từng giá trị ngoài; bản CTE gom nhóm một lần rồi join")
    f.text(16, 24, "Giao dịch đúng thời điểm cuối ngày (cut-off): 6.000 dòng của 6 lần đối soát, đo thật", "c-b")
    f.box(20, 44, 350, 270, "c-crash")
    f.text(195, 64, "Tương quan, SQL Server 2019 (12a)", "c-b", "middle")
    f.lines(36, 90, ["cho mỗi dòng s (sắp theo ORG_TRANS_DATE):",
                     "  thời điểm mới? → chạy lại bên trong:",
                     "    scan cả lab.cmp_days",
                     "    lọc CAST(sp.ngày) = CAST(s.ngày)",
                     "    MAX(ORG_TRANS_DATE)",
                     "  trùng thời điểm? → Row Count Spool"], "c-m", 17)
    inner = [o for o in R(s)["plans"][0]["ops"] if o["physical"] == "Clustered Index Scan"][-1]
    f.lines(36, 214, [f"bên trong chạy {vn(inner['actual_execs'])} lần (= số thời điểm khác nhau)",
                      f"{vn(inner['actual_rows'])} dòng đi qua, {vn(reads(s))} logical reads",
                      f"CPU {vn(cpu(s))} ms · elapsed {vn(el(s))} ms"], "c-s c-tcrash", 18)
    f.box(390, 44, 350, 270, "c-ok")
    f.text(565, 64, "CTE: GROUP BY một lần rồi JOIN (12c)", "c-b", "middle")
    f.lines(406, 90, ["1. scan lab.cmp_days một lần:",
                      "   GROUP BY ngày → 6 dòng (ngày, MAX)",
                      "2. scan lần hai, Hash Join theo thời điểm"], "c-m", 17)
    f.lines(406, 214, [f"2 lượt scan, {reads(c)} logical reads",
                       f"CPU {cpu(c)} ms · elapsed {el(c)} ms",
                       f"Optimizer SQL Server 2022 (compat 160) tự viết lại 12a thành đúng plan này (12b: {el('12b')} ms)"], "c-s c-tok", 18)
    f.save()


# ---------------------------------------------------------------- Phần 3
def fig_proc_udf():
    f = Fig("fig-proc-udf", 310, "Đổi chuỗi dd/MM/yyyy sang ngày trên 616.603 dòng VPB: UDF inline, UDF gọi từng dòng, biểu thức thẳng")
    f.text(16, 25, "TRANS_DATE_DDMMYYYY = '13/07/2026' trên 616.603 dòng VPB: bốn cách viết", "c-b")
    lanes = [("14a · UDF inline", "thân hàm được nhúng vào plan", f"{vn(el('14a'))} ms · CPU {cpu('14a')}", "c-comp"),
             ("14b · INLINE = OFF", "616.603 lời gọi hàm riêng", f"{vn(el('14b'))} ms · CPU {vn(cpu('14b'))}", "c-crash"),
             ("14c · biểu thức thẳng", "TRY_CONVERT(DATE, cột, 103)", f"{el('14c')} ms · CPU {cpu('14c')}", "c-ok"),
             ("14f · so chuỗi", "cột = '13/07/2026'", f"{el('14f')} ms · CPU {cpu('14f')}", "c-ok")]
    for i, (title, a, c, cls) in enumerate(lanes):
        x = 20 + i * 182
        f.box(x, 52, 172, 190, cls)
        f.text(x + 10, 76, title, "c-b")
        f.text(x + 10, 112, a, "c-s")
        f.line(f"M{x + 10},150 L{x + 162},150")
        f.text(x + 10, 176, c, "c-m")
        f.text(x + 10, 200, f"{vn(reads(title[:3]))} reads", "c-m")
    f.lines(20, 266, ["Cả bốn cùng scan 13.179 page: khác nhau ở CPU mỗi dòng. UDF không inline còn chặn parallelism và ẩn chi phí khỏi plan ngoài.",
                      f"Procedure (14q→14r): plan compile cho COMPARE_ID 752 dùng lại cho 760 → {vn(reads('14r'))} reads; WITH RECOMPILE (14s) → {vn(reads('14s'))}."], "c-s", 18)
    f.save()


def fig_checklist():
    f = Fig("fig-checklist", 400, "Bảng tra: triệu chứng trong plan, cách sửa, và số đo trước/sau trên dữ liệu đối soát")
    f.text(16, 24, "Thấy gì trong plan → làm gì → lab đo được bao nhiêu", "c-b")
    rows = [("Scan trên cột đang lọc", "index đúng cột; composite đúng thứ tự", f"{vn(reads('07b'))} → {reads('07d')} reads (07b→07d)"),
            ("Key Lookup chiếm % lớn", "INCLUDE cột thiếu, bớt cột SELECT", f"{vn(reads('04b'))} → {reads('04a')} reads (04b→04a)"),
            ("Hàm / CONVERT_IMPLICIT trên cột", "sargable: range nửa mở, đúng kiểu", f"{vn(reads('08h'))} → {reads('08i')} reads (08h→08i)"),
            ("LIKE '%…%' trên chuỗi dài", "full-text CONTAINS tiền tố", f"{vn(el('08j'))} → {el('08k')} ms (08j→08k)"),
            ("Ước tính lệch xa thực tế", "resolve tham số, stats FULLSCAN, RECOMPILE", f"{vn(reads('13m'))} vs {vn(reads('13l'))} (13m/13l)"),
            ("TOP + ORDER BY scan cả bảng", "index khớp WHERE + ORDER BY", f"{vn(reads('07n1'))} → {reads('07n4')} (07n1→07n4)"),
            ("Spool / toán tử chạy nghìn lần", "CTE / JOIN / window", f"{vn(el('12a'))} → {el('12c')} ms (12a→12c)")]
    for i, (a, b, c) in enumerate(rows):
        y = 44 + i * 48
        f.box(20, y, 220, 40, "c-crash")
        f.text(30, y + 24, a, "c-s")
        f.arrow(f"M242,{y + 20} L262,{y + 20}", "faint")
        f.box(264, y, 270, 40, "c-ok")
        f.text(274, y + 24, b, "c-s")
        f.box(544, y, 196, 40, "c-box")
        f.text(552, y + 24, c, "c-m")
    f.save()


def fig_evidence():
    f = Fig("fig-evidence", 205, "Hai lớp dẫn chứng: tài liệu Microsoft cho cơ chế, lab trên dữ liệu đối soát cho số đo")
    f.text(16, 24, "Một nhận định trong bài có hai nguồn với vai trò khác nhau", "c-b")
    for x, title, line1, line2, cls in [
            (20, "Microsoft Learn", "cơ chế và giới hạn", "page · index · stats · plan", "c-ok"),
            (392, "TUNING_LAB.recon", "số đo trên bản sao RECONCILIATION", "reads · CPU · elapsed · rows", "c-comp")]:
        f.box(x, 50, 348, 112, cls)
        f.text(x + 12, 76, title, "c-b")
        f.text(x + 12, 105, line1, "c-s")
        f.text(x + 12, 130, line2, "c-m")
    f.text(20, 188, "Tài liệu chính thống không xác nhận số đo riêng trên mini PC; có thể kiểm lại bằng script và output trong lab/.", "c-s")
    f.save()


def fig_journey():
    f = Fig("fig-journey", 376, "Hành trình một câu SQL: ứng dụng gửi câu lệnh, optimizer chọn plan dựa vào statistics và plan cache, execution engine chạy plan, storage engine đọc page qua buffer pool")
    f.text(16, 22, "Một câu SELECT đi qua những khối nào trong SQL Server (mô hình đơn giản hoá)", "c-b")
    top = [(20, "Ứng dụng", ["Spring Boot + JDBC", "gửi SQL + tham số"], "c-box", ""),
           (205, "Parse + bind", ["cú pháp, tên bảng,", "cột, kiểu dữ liệu"], "c-box", ""),
           (390, "Query optimizer", ["ước số dòng → cost", "→ chọn plan"], "c-comp", "Phần 2"),
           (575, "Execution engine", ["chạy từng toán tử", "theo plan"], "c-comp", "Phần 2")]
    for x, t, ls, cls, part in top:
        f.box(x, 46, 165, 84, cls)
        f.text(x + 12, 68, t, "c-b")
        f.lines(x + 12, 89, ls, "c-s", 16)
        if part:
            f.text(x + 165, 41, part, "c-m", "end")
    for x in (185, 370, 555):
        f.arrow(f"M{x},88 L{x + 18},88", "ok")
    for x, t, ls in [(330, "Statistics", ["phân bố giá trị cột"]), (500, "Plan cache", ["plan đã compile"])]:
        f.box(x, 160, 150, 56, "c-box")
        f.text(x + 12, 181, t, "c-b")
        f.text(x + 150, 155, "Phần 3", "c-m", "end")
        f.text(x + 12, 202, ls[0], "c-s")
    f.arrow("M420,160 L440,132", "faint")
    f.arrow("M560,160 L520,132", "faint")
    bot = [(575, "Storage engine", ["seek, scan, lookup", "trên B-tree"], "c-ok", "Phần 1"),
           (390, "Buffer pool (RAM)", ["page 8 KB đã nạp", "→ logical read"], "c-ok", "Phần 0–1"),
           (205, "Data file (đĩa)", ["page chưa có trong RAM", "→ physical read"], "c-box", "Phần 0")]
    for x, t, ls, cls, part in bot:
        f.box(x, 248, 165, 84, cls)
        f.text(x + 12, 270, t, "c-b")
        f.lines(x + 12, 291, ls, "c-s", 16)
        f.text(x + 165, 243, part, "c-m", "end")
    f.arrow("M657,130 L657,246", "ok")
    f.arrow("M575,290 L557,290", "ok")
    f.arrow("M390,290 L372,290", "faint")
    f.text(20, 270, "Kết quả đi ngược lại:", "c-s")
    f.text(20, 289, "toán tử → ứng dụng", "c-s")
    f.text(20, 358, "Logical reads đếm số lần đọc page trong buffer pool; physical reads chỉ xảy ra khi page chưa nằm trong RAM.", "c-s")
    f.save()


def fig_no_result_cache():
    """Demo 15: 5 lần chạy cùng một câu — page được cache, kết quả thì không."""
    runs = [R(f"15r{i}") for i in range(1, 6)]
    t = lambda r: next(iter(r["tables"].values()))
    txt = lambda lab, key: next(int(x.split("=")[1]) for x in R(lab)["text"] if x.startswith(key + "="))
    q = dict(kv.split("=") for kv in R("15q")["text"][0].split())
    f = Fig("fig-no-result-cache", 500, "SQL Server cache page và plan, không cache kết quả: 5 lần chạy cùng câu, logical reads lần nào cũng 25.770")
    f.text(16, 26, "Trong RAM có gì sau lần chạy đầu?", "c-b")
    items = [("c-ok", "Buffer pool: page dữ liệu", f"{vn(txt('15r1', 'buffer_pages'))} page của bảng (trước: {txt('15p', 'buffer_pages')})"),
             ("c-ok", "Plan cache: execution plan", f"{q['plans']} plan, dùng lại {q['executions']} lần"),
             ("c-crash", "Kết quả query", "không có — lần nào cũng tính lại")]
    for i, (cls, a, b) in enumerate(items):
        y = 44 + i * 70
        f.box(16, y, 260, 58, cls)
        f.text(28, y + 24, ("✓ " if cls == "c-ok" else "✗ ") + a, "c-b")
        f.text(28, y + 44, b, "c-s")
    x0, W = 330, 300
    f.text(x0, 26, "Cùng một câu, chạy 5 lần (demo 15)", "c-b")
    f.text(x0 + W + 12, 26, "elapsed", "c-s")
    for i, r in enumerate(runs):
        y = 44 + i * 38
        tb = t(r)
        disk = tb["physical_reads"] + tb["read_ahead"]
        f.text(x0 - 8, y + 18, f"lần {i + 1}", "c-s", "end")
        f.box(x0, y, W, 26, "c-ok", 3)
        if disk:
            f.box(x0, y, W * disk / tb["logical_reads"], 26, "c-comp", 3)
            f.text(x0 + 10, y + 18, f"{vn(tb['logical_reads'])} logical · {vn(disk)} từ đĩa", "c-m")
        else:
            f.text(x0 + 10, y + 18, f"{vn(tb['logical_reads'])} logical · 0 từ đĩa", "c-m")
        f.text(x0 + W + 12, y + 18, f"{r['times'][0]['elapsed_ms']} ms", "c-b")
    f.text(x0, 248, "nhanh hơn từ lần 2 vì page đã ở RAM, không phải vì có sẵn kết quả", "c-s")
    import re as _re
    x5 = (HERE / "plans" / "15r5.sqlplan").read_text()
    m = _re.search(r'PhysicalOp="Clustered Index Scan".*?<RunTimeCountersPerThread[^>]*?ActualRows="(\d+)"[^>]*?ActualRowsRead="(\d+)"', x5, _re.S)
    f.box(16, 268, 728, 76, "c-box")
    f.text(28, 292, "Lần 2–5 dữ liệu không đổi, vậy mà mỗi lần vẫn chạy lại từ đầu:", "c-b")
    f.text(28, 314, f"actual plan lần 5: Clustered Index Scan đọc {vn(int(m.group(2)))} dòng, trả {vn(int(m.group(1)))} dòng — y như lần 1", "c-m")
    f.text(28, 334, "Nếu có cache kết quả (kể cả loại tự huỷ khi dữ liệu đổi), lần 2–5 đã trả ngay mà không đọc page nào.", "c-s")
    f.box(16, 356, 728, 132, "c-box")
    f.text(28, 380, "Phản biện “lần 1 đã cache kết quả nên lần 2 mới nhanh”: làm lạnh lại, làm nóng bằng một câu KHÁC", "c-b")
    trial = [("15w", "câu khác (MAX DETAIL_ID): nạp page vào RAM"), ("15x", "câu đích chạy LẦN ĐẦU TIÊN"),
             ("15k1", "ngưỡng mới, kết quả chưa từng có"), ("15k3", "ngưỡng mới khác, kết quả khác")]
    for i, (lab, name) in enumerate(trial):
        y = 392 + i * 23
        tb = t(R(lab))
        disk = tb["physical_reads"] + tb["read_ahead"]
        f.text(28, y + 15, lab, "c-m")
        f.text(76, y + 15, name, "c-s")
        f.box(330, y + 2, 300 * (disk / tb["logical_reads"]) if disk else 300, 18, "c-comp" if disk else "c-ok", 3)
        f.text(338, y + 15, f"{vn(tb['logical_reads'])} logical · {vn(disk)} từ đĩa", "c-m")
        f.text(744, y + 15, f"{R(lab)['times'][0]['elapsed_ms']} ms", "c-b", "end")
    f.save()


def fig_cte_cost():
    """Demo 16: CTE không có chi phí riêng; tốn khi dùng nhiều lần hoặc đệ quy."""
    rows = [("16a", "CTE dùng 1 lần", "c-ok"), ("16b", "derived table, cùng logic", "c-ok"),
            ("16g", "CTE, câu ngoài không dùng SUM", "c-ok"), ("16c", "CTE dùng 2 lần", "c-comp"),
            ("16d", "#temp tính 1 lần, dùng 2 lần", "c-ok"), ("16e", "CTE đệ quy 100.000 số", "c-crash"),
            ("16f", "GENERATE_SERIES 100.000 số", "c-ok")]
    f = Fig("fig-cte-cost", 350, "Logical reads của 7 cách viết: CTE bằng derived table; tốn gấp đôi khi dùng 2 lần; CTE đệ quy đọc worktable 600.001 lần")
    f.text(16, 26, "Logical reads (thang log) và elapsed, demo 16", "c-b")
    import math
    mx = math.log10(600001)
    for i, (lab, name, cls) in enumerate(rows):
        y = 44 + i * 40
        r = reads(lab)
        f.text(16, y + 18, lab, "c-m")
        f.text(56, y + 18, name, "c-s")
        w = 300 * (math.log10(r) / mx if r > 1 else 0.004)
        f.box(290, y, max(w, 3), 26, cls, 3)
        f.text(290 + max(w, 3) + 8, y + 18, f"{vn(r)} reads", "c-m")
        f.text(744, y + 18, f"{el(lab)} ms", "c-b", "end")
    f.text(16, 336, "16a = 16b: CTE được thay thẳng vào câu (inline), không lưu kết quả. 16g: không dùng cột amt thì cũng không đọc nó.", "c-s")
    f.save()


def fig_temp_var():
    """Demo 17: #temp vs @table trên cùng 620.004 dòng."""
    txt = lambda lab: R(lab)["text"]
    kv = lambda lab, key: next(x.split("=", 1)[1] for x in txt(lab) if x.startswith(key + "="))
    objs = {x.split()[0].split("=")[1]: dict(t.split("=") for t in x.split()[1:]) for x in txt("17o")}
    var_name = next(k for k in objs if k != "#t")
    op = lambda lab, phys: next(o for o in R(lab)["plans"][0]["ops"] if o["physical"] == phys)
    f = Fig("fig-temp-var", 330, "#temp và @table cùng nằm trong tempdb; khác ở statistics, ước số dòng và transaction")
    f.text(285, 26, "#t (temp table)", "c-b", "middle")
    f.text(592, 26, "@t (table variable)", "c-b", "middle")
    rowsd = [
        ("Nơi lưu", f"tempdb, {vn(int(kv('17a', 'tempdb_pages')))} page", f"tempdb, {vn(int(kv('17b', 'tempdb_pages')))} page — tên {var_name}", "c-ok", "c-ok"),
        ("Statistics", f"{objs['#t']['stats']} (PK + {objs['#t']['auto_stats']} tự tạo)", f"{objs[var_name]['stats']} (chỉ PK, không tự tạo)", "c-ok", "c-comp"),
        ("Ước dòng '00'", f"{vn(round(op('17e', 'Merge Join')['est_rows']))} / thực 580.201", f"{vn(round(op('17f', 'Nested Loops')['est_rows']))} / thực 580.201", "c-ok", "c-crash"),
        ("Plan + reads", f"Merge Join · {vn(reads('17e'))} reads · {el('17e')} ms", f"Nested Loops · {vn(reads('17f'))} reads · {el('17f')} ms", "c-ok", "c-crash"),
        ("Sau ROLLBACK", f"{vn(int(kv('17r', 'temp_rows_after_rollback')))} dòng (hoàn tác)", f"{vn(int(kv('17r', 'var_rows_after_rollback')))} dòng (không hoàn tác)", "c-ok", "c-comp")]
    for i, (k, a, b, ca, cb) in enumerate(rowsd):
        y = 40 + i * 54
        f.text(16, y + 28, k, "c-b")
        f.box(140, y, 290, 44, ca)
        f.text(152, y + 27, a, "c-s")
        f.box(440, y, 304, 44, cb)
        f.text(452, y + 27, b, "c-s")
    f.text(16, 322, "Cả hai đều là bảng thật trong tempdb, page cũng qua buffer pool. @table không “nằm trong RAM” hơn #temp.", "c-s")
    f.save()


def fig_est_error():
    """Hai chiều lệch ước lượng: ước > thực và ước < thực, mỗi chiều làm hỏng cả cách đọc lẫn memory grant (demo 13, 17, 18)."""
    p = lambda lab: R(lab)["plans"][0]
    op = lambda lab, phys: next(o for o in p(lab)["ops"] if o["physical"] == phys)
    sem = dict(x.split("=") for x in R("18s")["text"][0].split())
    pool_mb = int(sem["target_kb"]) / 1024
    g1, u1 = p("18a1")["memory_grant_kb"], p("18a1")["memory_used_kb"]
    f = Fig("fig-est-error", 452, "Ước lượng sai theo hai chiều: ước quá cao giữ thừa bộ nhớ, ước quá thấp chọn plan lặp và cấp thiếu bộ nhớ", w=860)
    sel = 'svg[aria-labelledby="fig-est-error-t"]'
    f.o.append(f"<style>{sel} .c-b{{font-size:15px}}{sel} .c-s{{font-size:13px}}</style>")
    cols = [(14, "c-comp", "Ước > thực (đánh giá quá cao)", [
                ("Cách đọc", f"13n: ước {vn(op('13n', 'Clustered Index Scan')['est_rows'])}, thực 4", f"→ scan cả bảng {vn(reads('13n'))} reads (seek chỉ cần ~15)"),
                ("Memory grant", f"18a1: ước {vn(op('18a1', 'Sort')['est_rows'])}, thực 0 dòng vào Sort", f"→ cấp {vn(g1 / 1024)} MB, dùng {(f'{u1 / 1024:.1f}').replace('.', ',')} MB"),
                ("Ảnh hưởng", f"bộ nhớ cấp giữ tới hết query, query khác phải chờ", f"pool {vn(pool_mb)} MB ≈ {vn(pool_mb * 1024 / g1)} query như 18a1 cùng lúc"),
                ("Query này", "không chậm hơn (18a1 ≈ 18b ≈ 70 ms)", "cái giá do query KHÁC trả: wait RESOURCE_SEMAPHORE")]),
            (438, "c-crash", "Ước < thực (đánh giá quá thấp)", [
                ("Cách đọc", f"13k: ước {vn(op('13k', 'Index Seek')['est_rows'])}, thực 500.000 (sniffing)", f"→ seek + lookup {vn(reads('13k'))} reads, {el('13k')} ms"),
                ("Join", f"17f: @t ước {vn(round(op('17f', 'Clustered Index Scan')['est_rows']))}, thực 580.201", f"→ Nested Loops {vn(reads('17f'))} reads, {el('17f')} ms"),
                ("Memory grant", f"18c: cấp {vn(p('18c')['memory_grant_kb'] / 1024)} MB cho 580.201 dòng", f"→ Sort tràn tempdb: {vn(p('18c')['spill_pages'])} page ghi + đọc lại"),
                ("Query này", "chính query đó chậm, CPU và I/O tăng", "lỗi thấy được ngay trong plan của nó")])]
    for x, cls, head, rows in cols:
        f.box(x, 14, 408, 40, cls, 8)
        f.text(x + 204, 40, head, "c-b", "middle")
        for i, (k, a, b) in enumerate(rows):
            y = 66 + i * 84
            f.box(x, y, 408, 74, "c-box", 8)
            f.text(x + 12, y + 22, k, "c-b")
            f.text(x + 12, y + 44, a, "c-s")
            f.text(x + 12, y + 64, b, "c-s")
    f.text(14, 444, "Sửa cả hai chiều cùng một cách: cho optimizer biết giá trị / số dòng thật (RECOMPILE, #temp thay @table, statistics đúng).", "c-s")
    f.save()


def fig_join_tree():
    """Cây quyết định chọn thuật toán join vật lý (demo 10), kèm Big-O và số đo."""
    g = lambda lab: R(lab)["plans"][0]["memory_grant_kb"] / 1024
    mb = lambda x: f"{x:.1f}".replace(".", ",")
    tot = lambda lab: sum(v["logical_reads"] for v in R(lab)["tables"].values())
    f = Fig("fig-join-tree", 600, "Cây quyết định chọn thuật toán join: số dòng phía ngoài, index trên join key, thứ tự sắp", w=860)
    sel = 'svg[aria-labelledby="fig-join-tree-t"]'
    f.o.append(f"<style>{sel} .c-b{{font-size:16px}}{sel} .c-s{{font-size:13.5px}}{sel} .c-m{{font-size:12.5px;font-family:'Be Vietnam Pro',system-ui,sans-serif}}</style>")
    def node(cx, y, w, h, cls, lines):
        f.box(cx - w / 2, y, w, h, cls, 10)
        for i, (t, k) in enumerate(lines):
            f.text(cx, y + 24 + i * 20, t, k, "middle")
    node(430, 12, 470, 54, "c-box", [("JOIN: N dòng phía ngoài ⋈ M dòng phía trong", "c-b"), ("N là số dòng optimizer ƯỚC, không phải số thật", "c-s")])
    f.line("M430,66 L430,86")
    node(430, 86, 420, 54, "c-comp", [("N nhỏ so với M?", "c-b"), ("N · log M < N + M, tức N ≲ M / log M (vài phần trăm M)", "c-s")])
    f.line("M430,140 L430,154 M220,154 L640,154 M220,154 L220,172 M640,154 L640,172")
    f.text(232, 168, "có", "c-s"); f.text(652, 168, "không", "c-s")
    node(220, 172, 380, 54, "c-comp", [("Phía trong có index trên join key?", "c-b"), ("seek được theo từng giá trị của phía ngoài", "c-s")])
    node(640, 172, 380, 54, "c-comp", [("Hai phía đã sắp theo join key?", "c-b"), ("index cùng thứ tự ở cả hai phía", "c-s")])
    f.line("M220,226 L220,240 M115,240 L325,240 M115,240 L115,258 M325,240 L325,258")
    f.line("M640,226 L640,240 M535,240 L745,240 M535,240 L535,258 M745,240 L745,258")
    f.text(125, 254, "có", "c-s"); f.text(335, 254, "không", "c-s"); f.text(545, 254, "có", "c-s"); f.text(755, 254, "không", "c-s")
    leaves = [(115, "c-ok", [("Nested Loops + seek", "c-b"), ("O(N · log M), bộ nhớ O(1)", "c-s"),
                             (f"10a: 50 dòng → {vn(tot('10a'))} reads", "c-m"), (f"10d: 1.000 dòng → {vn(tot('10d'))} reads", "c-m")]),
              (325, "c-crash", [("Thiếu index", "c-b"), ("Loops sẽ là O(N · M)", "c-s"),
                                ("optimizer chuyển sang Hash", "c-m"), ("hoặc dựng Index Spool tạm", "c-m")]),
              (535, "c-ok", [("Merge Join", "c-b"), ("O(N + M), bộ nhớ ~0", "c-s"),
                             (f"10e: grant {mb(g('10e'))} MB, {el('10e')} ms", "c-m"), ("nhiều-nhiều: thêm worktable", "c-m")]),
              (745, "c-ok", [("Hash Join", "c-b"), ("O(N + M), bộ nhớ O(N)", "c-s"),
                             (f"10f: grant {mb(g('10f'))} MB, {el('10f')} ms", "c-m"), (f"10b: 500.000 dòng, {mb(g('10b'))} MB", "c-m")])]
    for cx, cls, lines in leaves:
        node(cx, 258, 200, 100, cls, lines)
    f.arrow("M325,358 L325,384 L745,384 L745,364", "faint")
    f.text(535, 378, "không có index thì thường về Hash", "c-m", "middle")
    node(430, 404, 820, 54, "c-box", [("Không chắc N lúc compile → Adaptive Join (SQL Server 2017+)", "c-b"),
                                       ("dựng sẵn cả Hash và Loops, chọn lúc chạy theo ngưỡng số dòng thật — 10b chọn Hash", "c-s")])
    node(430, 470, 820, 54, "c-crash", [("Ước N sai → đi sai nhánh", "c-b"),
                                         (f"10c ép Loops cho 500.000 dòng: {vn(tot('10c'))} reads, {el('10c')} ms — gấp {vn(tot('10c') / tot('10b'))} lần reads của Hash (10b)", "c-s")])
    f.text(430, 556, "Sửa ước lượng (statistics, sniffing, @table) trước khi nghĩ tới hint ép join.", "c-s", "middle")
    f.text(430, 580, "Merge cần sắp sẵn; nếu phải Sort trước thì thêm O(N log N + M log M) và thường thua Hash.", "c-m", "middle")
    f.save()


def fig_tuning_flow():
    """Cây quyết định khi query chậm (theo sơ đồ anh Hùng gửi 2026-12-14), gắn demo đo thật cho từng nhánh."""
    f = Fig("fig-tuning-flow", 700, "Quy trình tuning: đo, phân loại theo logical reads hoặc CPU time, kiểm ước/thực và waits, sửa một yếu tố, đo lại", w=860)
    sel = 'svg[aria-labelledby="fig-tuning-flow-t"]'
    f.o.append(f"<style>{sel} .c-b{{font-size:17px}}{sel} .c-s{{font-size:14px}}{sel} .c-m{{font-size:12px}}</style>")
    C = 380
    def node(y, w, h, cls, title, sub=None):
        f.box(C - w / 2, y, w, h, cls, 10)
        if sub:
            f.text(C, y + h / 2 - 4, title, "c-b", "middle")
            f.text(C, y + h / 2 + 18, sub, "c-s", "middle")
        else:
            f.text(C, y + h / 2 + 6, title, "c-b", "middle")
    node(14, 300, 46, "c-box", "Query chạy chậm")
    f.line(f"M{C},60 L{C},80")
    node(80, 440, 58, "c-ok", "Thu thập số đo", "STATISTICS IO · TIME · actual plan · waits")
    f.line(f"M{C},138 L{C},156 M200,156 L560,156 M200,156 L200,172 M560,156 L560,172")
    L_ = [("Scan quá nhiều", f"02b: {vn(reads('02b'))} reads cho 1 ngày"),
          ("Key Lookup nhiều", f"05a2: {vn(reads('05a2'))} reads"),
          ("Index chưa phù hợp", f"07b → 07d: {vn(reads('07b'))} → {vn(reads('07d'))} reads"),
          ("Điều kiện non-SARGable", f"08h → 08i: {vn(reads('08h'))} → {vn(reads('08i'))} reads")]
    R_ = [("UDF / chuyển kiểu", f"14b: {vn(el('14b'))} ms, 14c: {vn(el('14c'))} ms"),
          ("Sort / Hash", f"11c: Hash Aggregate {vn(cpu('11c'))} ms CPU"),
          ("Toán tử lặp nhiều", f"12a: chạy lại 5.922 lần, {vn(el('12a'))} ms"),
          ("Xử lý quá nhiều dòng", f"16e: CTE đệ quy {vn(reads('16e'))} reads")]
    for x0, title, sub, items in [(20, "Logical reads cao", "kiểm tra truy cập dữ liệu", L_), (400, "CPU time cao", "kiểm tra tính toán", R_)]:
        cx = x0 + 170
        f.box(x0, 172, 340, 58, "c-comp", 10)
        f.text(cx, 196, title, "c-b", "middle")
        f.text(cx, 218, sub, "c-s", "middle")
        f.line(f"M{cx},230 L{cx},246")
        f.box(x0, 246, 340, 196, "c-box", 10)
        for i, (a, b) in enumerate(items):
            y = 272 + i * 46
            f.text(x0 + 16, y, a, "c-s")
            f.text(x0 + 16, y + 18, b, "c-m")
    f.line(f"M190,442 L190,462 M570,442 L570,462 M190,462 L570,462 M{C},462 L{C},478")
    node(478, 560, 62, "c-ok", "Kiểm tra estimate / actual và waits", "statistics · sniffing · lock · I/O · memory")
    f.line(f"M{C},540 L{C},556")
    node(556, 440, 46, "c-box", "Đưa ra giả thuyết, sửa MỘT yếu tố")
    f.line(f"M{C},602 L{C},618")
    node(618, 440, 50, "c-ok", "Đo lại và so số đo trước / sau")
    # nhánh chờ: elapsed cao, CPU + reads thấp
    f.arrow("M600,109 L756,109 L756,509 L662,509", "comp")
    f.text(812, 290, "elapsed cao,", "c-s", "middle")
    f.text(812, 290 + 18, "CPU + reads", "c-s", "middle")
    f.text(812, 290 + 36, "thấp:", "c-s", "middle")
    f.text(812, 290 + 54, "đang chờ", "c-b", "middle")
    # vòng lặp: chưa đạt thì đo lại
    f.arrow("M160,643 L8,643 L8,109 L158,109", "faint")
    f.text(14, 470, "chưa đạt", "c-s")
    f.save()


if __name__ == "__main__":
    ASSETS.mkdir(exist_ok=True)
    F = facts()
    for fn in [fig_page, fig_slot_search, fig_slot_insert, fig_seek_scan, fig_nc_lookup, fig_selectivity, fig_select_star,
               fig_composite, fig_optimizer, fig_sarg, fig_logical_order, fig_joins, fig_aggregate, fig_correlated,
               fig_proc_udf, fig_checklist, fig_evidence, fig_journey, fig_no_result_cache, fig_cte_cost, fig_temp_var, fig_est_error, fig_join_tree, fig_tuning_flow]:
        fn()
    for fn in [fig_slot_delete, fig_page_real, fig_extent, fig_btree, fig_btree_capacity, fig_include, fig_heap_rid]:
        fn(F)
    print("đã vẽ sơ đồ khái niệm vào", ASSETS)
