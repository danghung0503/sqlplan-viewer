# Slide "Tuning query SQL Server" — outline để duyệt

> **2026-12-15:** `slides/deck.html` đã thay bằng deck seminar 57 slide (SQL-Server-Query-Tuning v1.2), sửa trực tiếp file HTML đó. Dàn ý 32 slide dưới đây là của deck cũ; `lab/build_slides.py` giờ chỉ sinh `slides/deck-legacy.html` (không commit).

Nguồn: bài giảng hiện tại (Phần 0–3, `lesson-query-tuning*.html`), không dùng outline cũ theo video (`source/outline.md`)
hay deck cũ `sql-query-tuning-2026-12-13.pptx` (số liệu orders/customers). Mọi số dưới đây là số đo thật trong `lab/results/`.

Quy ước mỗi slide: **tiêu đề là một câu kết luận**, một hình chính, tối đa 3 ý. Số đo kèm mã demo nhỏ ở góc (vd `02a`).
Câu SQL chỉ hiện khi chính câu đó là bài học; còn lại để ở speaker notes.
Không có slide hỏi khán giả / đoán trước: kết quả hiện ngay trên cùng slide (đã chốt).

Dự kiến: **32 slide**, ~60–75 phút trình bày, khán giả là dev backend Java đã biết SQL.

---

## Mở đầu (3 slide)

| # | Tiêu đề (kết luận) | Hình chính | Số / ý |
|---|---|---|---|
| 1 | Tuning query SQL Server — từ page 8 KB tới execution plan | bìa | dữ liệu đối soát thật, SQL Server 2022, mini PC |
| 2 | Cùng một bảng 620.004 dòng: một câu đọc 3 page, câu kia đọc 27.029 page | 2 câu SQL + 2 cột số lớn | `02a` 3 reads · `02b` 27.029 reads — số hiện ngay cùng câu SQL |
| 3 | Bài trả lời 4 câu hỏi | danh sách 4 câu hỏi → Phần 0–3 | lưu ở đâu · index tìm thế nào · vì sao có index không dùng · ai quyết định |

## Phần 0 — Cách thực thi query trong SQL Server (4 slide)

| # | Tiêu đề | Hình | Số / ý |
|---|---|---|---|
| 4 | Một câu SQL đi qua optimizer rồi mới tới storage engine | `fig-journey` | 2 giai đoạn: quyết định (ước tính) ↔ chạy thật (dữ liệu thật) |
| 5 | Logical reads đếm lượt đọc page, không đếm page | `fig-journey` (zoom buffer pool) + 1 cột số | `05a2`: 1.778.318 lượt đọc trên bảng chỉ 25.770 page |
| 6 | Mỗi con số trả lời một câu hỏi khác nhau | bảng 6 dòng: logical/physical/read-ahead, CPU, elapsed, cost | `02b` CPU 115 ms > elapsed 20 ms (16 thread) |
| 7 | So logical reads trước; elapsed cao mà CPU, reads thấp là đang chờ | sơ đồ 3 nhánh I/O · CPU · chờ | quy ước đo của cả bài |

## Phần 1 — Cấu trúc lưu trữ và index (11 slide)

| # | Tiêu đề | Hình | Số / ý |
|---|---|---|---|
| 8 | Dữ liệu nằm trong page 8 KB; slot array giữ thứ tự key | `fig-page` | header 96 B, dòng ghi xuôi, slot mọc ngược |
| 9 | Chèn vào giữa chỉ dời 2 byte slot, không dời dữ liệu | `fig-slot-insert` | xoá = ghost record → cleanup → compaction (1 dòng, chi tiết để notes) |
| 10 | Index là B+ tree 3 tầng: tìm một key đọc 3 page | `fig-btree` | root 55 mục · 55 page giữa · 25.713 page lá · `01e` 3 reads |
| 11 | "Index Seek" có thể đọc 3 page hoặc 4.158 page | ảnh chụp mô phỏng B+ tree (point vs range) | `02a` 3 · `02c` 4.158 (99.986 dòng) |
| 12 | Clustered index: lá chính là dòng dữ liệu; scan không phải lúc nào cũng chậm | `fig-seek-scan` | `02d` TOP 50 scan dừng sớm |
| 13 | Non-clustered thiếu cột thì phải Key Lookup cho từng dòng | `fig-nc-lookup` | `03c` 3 reads → `03a` 6 reads |
| 14 | Quá tipping point, optimizer bỏ index và scan | `chart-tipping` (hoặc ảnh mô phỏng) | seek tới 6.500 dòng, scan từ 7.000 (≈1,1 % — riêng lab này) |
| 15 | Covering index: màn hình đối soát đọc 3 page | `fig-include` | `04a` 3 · `04b` 3.157 · `04c` 4.205 · `04d` 165 |
| 16 | Cột ít giá trị: chỉ có ích khi hỏi giá trị hiếm | `fig-selectivity` | '00' scan 25.770 vs ép index 1.778.318 · '01' seek 10.436 |
| 17 | Thứ tự cột composite quyết định seek hay scan | `fig-composite` | `07a` 5 · `07b` 3.713 · `07e` 37 vs `07f` 10 |
| 18 | Mỗi index thêm cho đọc là tiền trả bằng ghi | biểu đồ 2 cột | INSERT 100.000 dòng: elapsed 327 → 1.597 ms (~4,9×), CPU ~3,9× |

(Heap/RID, extent/IAM, SELECT * để speaker notes hoặc slide phụ lục.)

## Phần 2 — Query optimizer và execution plan (8 slide)

| # | Tiêu đề | Hình | Số / ý |
|---|---|---|---|
| 19 | Đọc plan từ phải sang trái; 4 cặp số đáng nhìn | `plan-03a` + chú thích thuộc tính | est/actual rows · rows/rows read · executions · seek predicate/predicate |
| 20 | Optimizer không chạy thử: chọn plan theo số dòng ước tính | `fig-optimizer` | ước sai làm tăng nguy cơ chọn plan tệ |
| 21 | Bọc cột trong hàm làm mất seek (trừ vài ngoại lệ) | `fig-sarg` | `08a` 31 · `08b` 1.693 · `08c` CAST AS DATE vẫn 31 |
| 22 | JDBC gửi NVARCHAR biến seek 3 page thành scan 2.776 page | cặp plan `08h`/`08i` | `sendStringParametersAsUnicode=false` |
| 23 | Trang 400 đọc gấp 20 lần trang 1 dù cùng trả 50 dòng | cặp plan `09a`/`09b` | 1.215 vs 24.307 reads → keyset pagination |
| 24 | Không có join "tốt nhất": Loops cho ít dòng, Hash cho nhiều | `fig-joins` | ép Loops 500.000 dòng: 3.074.230 reads, 1.270 ms vs Hash 475 ms |
| 25 | Subquery tương quan: compat 150 chạy lại 5.922 lần, compat 160 tự gỡ | `fig-correlated` | `12a` 2.745 ms · `12b` 3 ms · CTE 2 ms |
| 26 | Case NAPAS: đổi ORDER BY không cứu được row goal | cặp plan `07n1`/`07n4` | 87.879 reads → tắt row goal 640 → ép index 165 |

(Hash vs Stream Aggregate để notes.)

## Phần 3 — Statistics, đơn vị thực thi và quy trình tuning (5 slide)

| # | Tiêu đề | Hình | Số / ý |
|---|---|---|---|
| 27 | Optimizer đoán số dòng từ histogram | `chart-histogram` | 752 = 4 dòng, 760 = 500.000; biến cục bộ → 51.667 cho mọi giá trị |
| 28 | Parameter sniffing: plan của 4 dòng chạy cho 500.000 dòng | ảnh mô phỏng sniffing (ma trận 2×2) | 15 · 1.501.368 · 25.770 · RECOMPILE; PSP không áp dụng ở lab |
| 29 | ROLLBACK vẫn làm stats tự cập nhật lấy mẫu | sơ đồ ngưỡng 24.899 | ước 752: 4 → ~787 → FULLSCAN trả lại 4 |
| 30 | Cùng 13.179 reads, UDF không inline chậm gấp 13–40 lần | `fig-proc-udf` | 64 ms · 200 ms · 2.586 ms — chậm vì CPU, không vì I/O |
| 31 | Checklist: triệu chứng → nguyên nhân → cách sửa | `fig-checklist` | thêm nhánh "chờ" (waits/blocking) |

## Kết (1 slide)

| # | Tiêu đề | Hình | Số / ý |
|---|---|---|---|
| 32 | 3 điều mang về service | — | đo logical reads trước · nhìn est/actual · index có giá khi ghi; đề xuất NAPAS cho reconciliation-service |

---

## Đã chốt (2026-12-14)

1. Giữ **32 slide**.
2. Deck **HTML**: `slides/deck.html`, sinh bằng `lab/build_slides.py` (cùng số đo / câu SQL với bài giảng).
3. Mô phỏng thay bằng **hình tĩnh**: `fig-btree-range`, `chart-tipping`, `fig-sniffing`.
4. **Demo nào cũng hiện câu SQL** kèm số đo.
5. Không có slide hỏi khán giả.
