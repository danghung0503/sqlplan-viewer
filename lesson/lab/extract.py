#!/usr/bin/env python3
"""Tách output của sqlcmd (một file demo) thành plan XML + số đo.

  python3 extract.py out/02_seek_scan.out

Quy ước trong file .sql: trước mỗi câu cần đo có dòng
    PRINT '### <nhãn> | <mô tả>';
Mọi thứ tới dấu ### kế tiếp thuộc về nhãn đó:
  - <ShowPlanXML ...>     -> plans/<nhãn>.sqlplan  (nhiều plan thì thêm _2, _3)
  - "Table 'x'. Scan count a, logical reads b ..."   -> reads theo bảng
  - "SQL Server Execution Times: CPU time = c ms, elapsed time = e ms" ngay sau plan
  - các dòng còn lại (kết quả query, message) -> 'text' (tối đa 60 dòng)
Kết quả gộp vào results/<demo>.json.
"""
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NS = {"p": "http://schemas.microsoft.com/sqlserver/2004/07/showplan"}
HERE = Path(__file__).resolve().parent
TABLE_RE = re.compile(r"Table '([^']+)'\. Scan count (\d+), logical reads (\d+), physical reads (\d+).*?read-ahead reads (\d+)")
TIME_RE = re.compile(r"CPU time = (\d+) ms,\s+elapsed time = (\d+) ms")
# Che mã giao dịch / số tài khoản / CIF trong mọi output (dữ liệu RECONCILIATION):
# token có >= 9 chữ số liền (kèm tiền tố chữ) hoặc dạng ABCD-12345678 -> giữ 4 ký tự đầu + ***.
SENSITIVE_RE = re.compile(r"(?<![\d.])\b[A-Za-z]{0,4}-?\d{9,}\b(?!\.\d)|\b[A-Za-z]{2,4}-\d{6,}\b")


def mask(text):
    return SENSITIVE_RE.sub(lambda m: m.group(0)[:4] + "***", text)


def plan_summary(xml_text):
    root = ET.fromstring(xml_text)
    stmt = root.find(".//p:StmtSimple", NS)
    qp = root.find(".//p:QueryPlan", NS)
    out = {
        "statement": (stmt.get("StatementText") or "").strip() if stmt is not None else "",
        "est_cost": float(stmt.get("StatementSubTreeCost", 0)) if stmt is not None else None,
        "est_rows": float(stmt.get("StatementEstRows", 0)) if stmt is not None else None,
        "dop": int(qp.get("DegreeOfParallelism", 1)) if qp is not None else None,
        "ops": [],
    }
    qts = root.find(".//p:QueryTimeStats", NS)
    if qts is not None:
        out["xml_cpu_ms"] = int(qts.get("CpuTime"))
        out["xml_elapsed_ms"] = int(qts.get("ElapsedTime"))
        if qts.get("UdfCpuTime"):
            out["udf_cpu_ms"] = int(qts.get("UdfCpuTime"))
            out["udf_elapsed_ms"] = int(qts.get("UdfElapsedTime"))
    mg = root.find(".//p:MemoryGrantInfo", NS)
    if mg is not None:
        out["memory_grant_kb"] = int(mg.get("GrantedMemory", 0))
        out["memory_used_kb"] = int(mg.get("MaxUsedMemory", 0))
        out["memory_desired_kb"] = int(mg.get("DesiredMemory", 0) or 0)
        out["memory_grant_feedback"] = mg.get("IsMemoryGrantFeedbackAdjusted", "")
    spills = root.findall(".//p:SpillToTempDb", NS)
    if spills:
        out["spill_levels"] = max(int(x.get("SpillLevel", 0) or 0) for x in spills)
        det = root.findall(".//p:SortSpillDetails", NS) + root.findall(".//p:HashSpillDetails", NS)
        out["spill_pages"] = sum(int(x.get("WritesToTempDb", 0) or 0) for x in det)
    if root.find(".//p:MissingIndexes", NS) is not None:
        mi = root.find(".//p:MissingIndexGroup", NS)
        out["missing_index_impact"] = float(mi.get("Impact")) if mi is not None else None
    for op in root.iter("{%s}RelOp" % NS["p"]):
        rows = execs = reads = 0
        has_rt = False
        for c in op.findall("p:RunTimeInformation/p:RunTimeCountersPerThread", NS):
            has_rt = True
            rows += int(c.get("ActualRows", 0))
            execs += int(c.get("ActualExecutions", 0))
            reads += int(c.get("ActualLogicalReads", 0) or 0)
        obj = op.find("./*/p:Object", NS)
        phys = op.get("PhysicalOp")
        ix = op.find("p:IndexScan", NS)
        if ix is not None and ix.get("Lookup") == "1" and phys == "Clustered Index Seek":
            phys = "Key Lookup"
        out["ops"].append({
            "id": int(op.get("NodeId")),
            "physical": phys,
            "logical": op.get("LogicalOp"),
            "object": (obj.get("Table", "") + "." + obj.get("Index", "")).replace("[", "").replace("]", "") if obj is not None else "",
            "est_rows": float(op.get("EstimateRows")),
            "est_execs": float(op.get("EstimateRebinds", 0)) + float(op.get("EstimateRewinds", 0)) + 1,
            "actual_rows": rows if has_rt else None,
            "actual_execs": execs if has_rt else None,
            "actual_reads": reads if has_rt else None,
            "subtree_cost": float(op.get("EstimatedTotalSubtreeCost")),
            "est_io": float(op.get("EstimateIO")),
            "est_cpu": float(op.get("EstimateCPU")),
        })
    return out


def main(path):
    path = Path(path)
    demo = path.stem
    plans_dir = HERE / "plans"
    plans_dir.mkdir(exist_ok=True)
    (HERE / "results").mkdir(exist_ok=True)
    sections = {}
    order = []
    cur = None
    pending_time = False
    # sqlcmd cắt dòng ở 65.535 ký tự (-w tối đa): nối các mảnh của một ShowPlanXML lại.
    lines, buf = [], None
    masked = mask(path.read_text(errors="replace"))
    path.write_text(masked)
    for raw in masked.splitlines():
        if buf is not None:
            buf += raw
            if "</ShowPlanXML>" in raw:
                lines.append(buf)
                buf = None
            continue
        if "<ShowPlanXML" in raw and "</ShowPlanXML>" not in raw:
            buf = raw
            continue
        lines.append(raw)
    for raw in lines:
        line = raw.rstrip()
        if line.startswith("### "):
            label, _, desc = line[4:].partition("|")
            cur = {"label": label.strip(), "desc": desc.strip(), "tables": {}, "times": [], "plans": [], "text": []}
            sections[cur["label"]] = cur
            order.append(cur["label"])
            pending_time = False
            continue
        if cur is None:
            continue
        if "<ShowPlanXML" in line:
            xml = line[line.index("<ShowPlanXML"):]
            n = len(cur["plans"]) + 1
            name = cur["label"] + ("" if n == 1 else f"_{n}")
            (plans_dir / f"{name}.sqlplan").write_text(xml)
            summ = plan_summary(xml)
            summ["file"] = f"plans/{name}.sqlplan"
            cur["plans"].append(summ)
            pending_time = True
            continue
        m = TABLE_RE.search(line)
        if m:
            t = cur["tables"].setdefault(m.group(1), {"scan_count": 0, "logical_reads": 0, "physical_reads": 0, "read_ahead": 0})
            t["scan_count"] += int(m.group(2))
            t["logical_reads"] += int(m.group(3))
            t["physical_reads"] += int(m.group(4))
            t["read_ahead"] += int(m.group(5))
            continue
        if "SQL Server Execution Times" in line or "parse and compile time" in line:
            continue
        m = TIME_RE.search(line)
        if m:
            if pending_time:
                cur["times"].append({"cpu_ms": int(m.group(1)), "elapsed_ms": int(m.group(2))})
                pending_time = False
            continue
        if line.strip() and len(cur["text"]) < 60:
            cur["text"].append(line[:400])
    res = [sections[k] for k in order]
    (HERE / "results" / f"{demo}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    for s in res:
        reads = ", ".join(f"{k}={v['logical_reads']}" for k, v in s["tables"].items())
        shape = " | ".join(" > ".join(o["physical"] for o in p["ops"]) for p in s["plans"])
        t = s["times"][0] if s["times"] else {}
        print(f"{s['label']:<10} reads[{reads}] cpu={t.get('cpu_ms')} el={t.get('elapsed_ms')}  {shape[:150]}")


if __name__ == "__main__":
    for a in sys.argv[1:]:
        main(a)
