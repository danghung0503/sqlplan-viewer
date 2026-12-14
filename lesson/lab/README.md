# Lab — tuning query SQL Server trên bản sao dữ liệu đối soát

Mọi demo của bài giảng (`../lesson-query-tuning*.html`) chạy thật trên SQL Server 2022 (container `devops-mssql`
trên mini PC), DB riêng **`TUNING_LAB`**. Dữ liệu là bản sao chỉ-đọc từ DB `RECONCILIATION` vào schema `recon`.

## Chạy

```bash
cd tools/sqlplan-viewer/lesson/lab
./run_demo.sh all            # 00_setup (sao dữ liệu + index gốc + full-text, ~2 phút) rồi 01…14, rồi extract.py
./run_demo.sh 08_sargability # chạy lại một demo
python3 plan2svg.py --all    # vẽ plan  -> ../assets/plan-*.svg
python3 charts.py            # tipping point, histogram
python3 concepts.py          # sơ đồ khái niệm (đọc số từ out/ và results/)
python3 build_lesson.py      # sinh 4 trang HTML (lời giảng lấy số từ results/)
python3 inline_svg.py        # nhúng SVG + bảng số đo vào HTML
```

- Mật khẩu `sa` lấy từ biến môi trường **trong container** (`SQLCMDPASSWORD="$MSSQL_SA_PASSWORD"`), không ra ngoài, không ghi file.
- Output: `out/NN_*.out` (text), `plans/*.sqlplan` (actual plan), `results/NN_*.json` (reads/CPU/elapsed/ước-thực theo nhãn demo).
- `extract.py` **che** mọi chuỗi số dài (mã FT, số tham chiếu…) thành `XXXX***` trong out/plans/results trước khi parse.
  Bài không chứa giá trị nghiệp vụ từng dòng — chỉ số đếm, khoá kỹ thuật (DETAIL_ID), plan.

## Quy tắc an toàn

- `RECONCILIATION` chỉ được **đọc** (`SELECT … INTO … WITH (NOLOCK)`, MAXDOP 1) trong `00_setup.sql`; không index/stats/ghi gì ở DB đó.
- Mọi index/bảng phụ của lab mang tiền tố `lab_` / schema `lab`; `dbo.lab_reset` dọn chúng đầu mỗi demo.
- Không `DBCC FREEPROCCACHE` (server dùng chung) — demo 13 dùng comment NEWID để có cache entry mới.
- Không đổi cấu hình server; query nặng dùng `OPTION (MAXDOP 1)`. Nặng nhất: 08j (~3,7 s), 12a (~2,7 s).

## Dọn

```sql
-- chạy ở DB master
ALTER DATABASE TUNING_LAB SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
DROP DATABASE TUNING_LAB;   -- ~2,1 GB trên /data/mssql
```
