# sql-tuning — bàn giao bài giảng tuning query SQL Server

Đọc file này trước khi làm tiếp. Mục tiêu, trạng thái, cách chạy lab và việc còn lại đều ở đây.

## Mục tiêu

Một **bài giảng HTML tiếng Việt** về tuning query trong SQL Server. Bài phục vụ **học hiểu nền tảng**, không phải điểm qua:
mỗi khái niệm phải giải thích **vì sao** bằng cơ chế bên trong (page 8 KB, các tầng B-tree, vì sao lookup tốn, cách optimizer
dùng cost/cardinality, vì sao bọc cột trong hàm làm mất seek…), có **số đo thật** chạy trên SQL Server của mini PC, nêu hiểu
lầm thường gặp, và có 2–3 câu hỏi tự kiểm tra cuối mỗi phần (đáp án đặt ở cuối trang hoặc trong `<details>`).
Sau bài giảng sẽ dựng **bộ slide chi tiết** từ chính bài này, nên mỗi mục cần một hình chính rõ ràng, dùng lại được.

## Nguồn nội dung

- `source/outline.md`: dàn ý rút từ video YouTube `8vQU73xVUGw` ("SQL Server Indexes & Query Tuning | Execution Plans,
  Procedures, UDFs", ~6 giờ). Gồm 21 chương có mốc thời gian, 16 slide đề xuất, câu lệnh, số liệu video, và checklist.
  Nhãn **[bổ sung]** là kiến thức ngoài video; **[tái dựng]** là câu lệnh được dựng lại từ lời giảng.
- `source/transcript-en.txt`: phụ đề tiếng Anh kèm mốc thời gian, dùng để đối chiếu. Chỉ dùng cục bộ: **không commit file này**
  (nội dung của người khác).

## Quy ước trình bày

Theo `learning/system-design/lessons/AUTHORING.md` (đọc trước, kèm 1–2 bài mẫu cùng thư mục): visual-first, **≥1 hình mỗi h2**,
cách nhúng asset, CSS chung. Bài đặt ở thư mục này:

- `lesson-query-tuning.html`: bài chính. Nếu quá dài, chia 2–3 file theo phần và thêm trang mục lục.
- `assets/`: SVG (plan + sơ đồ khái niệm + biểu đồ).
- `lab/`: toàn bộ script, kết quả đo thô.

Mỗi demo trong bài viết theo khuôn: **mục tiêu → câu lệnh → hình plan → bảng số đo** (logical reads, CPU, elapsed,
est vs actual rows) **→ giải thích cơ chế → bài học**. Ghi mốc thời gian video tương ứng. Số liệu trong bài là số **đo được**;
chỗ khác video ghi "video: X, đo được: Y". Không bịa số liệu.

## ĐỔI HƯỚNG 2026-12-13 22:00 — đo trên dữ liệu thật RECONCILIATION

Mọi demo phải chạy trên **bản sao** dữ liệu của DB `RECONCILIATION` (cùng container), không dùng orders/customers/students sinh giả nữa.
- **Không sửa RECONCILIATION**: chỉ đọc để sao (`SELECT … INTO … WITH (NOLOCK) OPTION (MAXDOP 1)`). Không index, không stats, không ghi.
- `lab/00_setup.sql` sao 7 bảng sang `TUNING_LAB.recon.*` và tạo lại **đúng** index gốc (PK, IX_CMP_DETAIL_*, IX_COMPARE_STATUS_PAGE, IX_NAPAS_*,
  IDX_*_BUSINESS_DATE, full-text trên TAG của bảng e-wallet). Bảng/index bài lab tự thêm: schema `lab.*`, index tên `lab_*`; `dbo.lab_reset` xoá chúng.
- Số dòng thật (sys.partitions index 0/1): TRANSACTION_COMPARE_DETAIL 620.004 (284 MB), VPB_DETAIL 616.603 (103 MB), MERCHANT_DETAIL 616.603 (86 MB),
  NAPAS_TRANSACTION_COMPARE_DETAIL 2.963.123 (1.131 MB), 3 bảng header 107 dòng. (Con số 1,86M / 8,9M trước đây là cộng trùng nhiều allocation unit.)
  Setup ~2 phút (sao 5 s, index 29 s, chờ full-text ~90 s). TUNING_LAB ~2,1 GB; /data mini PC còn ~101 GB.
- **Không đưa dữ liệu nhạy cảm từng dòng vào bài**: chỉ số đếm, plan, tên cột, khoá DETAIL_ID. `lab/extract.py` che mọi token ≥9 chữ số
  (FT, trace code, tài khoản, CIF) thành `XXXX***` trong out/, plans/, results/. Demo nên trả về aggregate hoặc gán biến.
- Góp ý anh Hùng cho phần page 8 KB: sơ đồ "bản đồ byte" (header 96 B, dòng ghi xuôi theo thứ tự chèn 30/52/45, slot array mọc ngược giữ thứ tự khoá),
  mục "Vì sao cần slot array 2 byte" 3 ý (binary search; chèn không dời dữ liệu; xoá = ghost record + ghost cleanup + compaction [bổ sung, đính chính];
  heap để slot rỗng offset 0), khung "trên dữ liệu thật" từ DBCC PAGE. Số đo nằm ở demo 01 (01p, 01g0–g5, 01h0–h1).

## Trạng thái (2026-12-13 23:30)

| Phần | Trạng thái |
|---|---|
| `00_setup.sql` sao dữ liệu thật | xong |
| `extract.py` che dữ liệu nhạy cảm | xong |
| Demo 01–14 trên recon | xong |
| `concepts.py` viết lại cho recon (fig-page bản đồ byte, fig-slot-search/insert/delete, fig-page-real, fig-extent, fig-btree… 24 hình, số đọc từ out/ + results/) | xong |
| 4 trang HTML — **cả 4 giờ sinh từ `lab/build_lesson.py`** (phần 1 không còn viết tay), lời giảng lấy số qua `N()/T()/E()` từ results | xong |
| Mạch mới phần 1: page 8 KB → slot array → page thật → extent/IAM → B-tree → clustered seek/scan → NC + lookup + tipping → INCLUDE → heap/RID → độ chọn lọc + chi phí ghi → SELECT * → composite | xong |
| Mỗi phần: hộp "Tóm tắt" 3 dòng + quiz mỗi h2; trang mục lục có mạch bài, bảng dữ liệu, bảng thuật ngữ | xong |
| Đợt 1 theo review sư phạm (2026-12-14): Phần 0 (`lesson-query-tuning-0-nen.html`, hình `fig-journey`), khối `predict()` đoán trước, `sim()` + `assets/sims.js` (B+ tree, tipping point, sniffing — chỉ dùng số đo thật), Phần 2 mở bằng "Đọc một plan đơn giản" và NAPAS thành case study cuối, sửa các câu nói tuyệt đối | xong |
| Demo đo thật theo yêu cầu (2026-12-14): 15 không cache kết quả (Phần 0, cache lạnh riêng TUNING_LAB bằng OFFLINE/ONLINE), 16 CTE có gây tải không (Phần 2), 17 #temp vs @table (Phần 3); deck 32 slide chưa có 3 demo này | xong |
| Còn lại từ review: chia nhỏ 21 bài + khuôn 9 bước, animation JOIN, cây quyết định thay checklist, PSP demo riêng, chuẩn hoá benchmark (chạy lại lab) | chưa |
| `lab/README.md` (chạy, che dữ liệu, lệnh DROP) | xong |
| Chạy lại toàn bộ từ đầu + headless Chrome | xong 2026-12-13 23:50: `run_demo.sh all` 19 phút 32 s (setup 854 s — chậm hơn ~2 phút lần trước, chủ yếu full-text + máy bận; demo 01 286 s do chờ ghost cleanup; 02–14 ~30 s), 0 lỗi; vẽ lại 89 plan + chart + concept, build 4 trang; tipping lần này 6.500 seek / 7.000 scan. Ảnh chụp ổn, plan rộng phải cuộn ngang |

| Bố cục demo (góp ý 2026-12-14): mỗi biến thể một khối = tiêu đề → đúng câu lệnh (trích từ `lab/NN_*.sql` giữa `SET STATISTICS XML ON/OFF`, tự xuống dòng bằng `fmt_sql`) → plan ngay dưới → dòng số đo → nhận xét; cặp so sánh (`pairs=`) đặt 2 cột + bảng so sánh; khai báo chung ở đầu demo | xong |
| Plan SVG vẽ ngang như SSMS (gốc trái, dữ liệu chảy phải→trái; theo yêu cầu anh Hùng 2026-12-14), bỏ mọi `<title>` tooltip, kích thước tự nhiên co theo cột | xong |
| Bố cục trang rộng: cột nội dung tới 72rem, văn xuôi 75ch; sidebar trái thành ngăn kéo (nút "Mục lục") dưới 1600px, sidebar phải thành ngăn kéo (nút "Trên trang này") dưới 1400px; kiểm 1440/1920px: 0 khối code/plan tràn ngang ở demo 03, 08, 10, 13 | xong |

Sửa nội dung: sửa `lab/build_lesson.py` rồi `python3 build_lesson.py && python3 inline_svg.py` — **không sửa tay HTML** (sẽ bị ghi đè).

## Chạy lab

Mọi script chạy từ `lab/`. SQL Server là container `devops-mssql` (2022) trên mini PC `hungdv@100.97.90.55` (tailnet, không sudo).

```sh
cd tools/sqlplan-viewer/lesson/lab
DB=master ./run.sh 00_setup.sql                  # tạo lại TUNING_LAB + sao dữ liệu RECONCILIATION (2–15 phút tuỳ tải)
./run_demo.sh 02_seek_scan.sql                   # chạy demo → out/, plans/, results/
python3 plan2svg.py …                            # xem đầu file để biết tham số
python3 charts.py; python3 concepts.py           # biểu đồ + sơ đồ khái niệm → ../assets/
```

`run.sh` đọc mật khẩu `sa` từ biến môi trường **bên trong** container, nên mật khẩu không đi qua máy này.

Giới hạn khi dùng server chung:
- Chỉ đọc/ghi trong DB `TUNING_LAB`. Container có DB của dịch vụ khác, gồm cả prod VietAudio: không động tới.
- Không đổi cấu hình server (`sp_configure`, MAXDOP server…), không restart container.
- Query nặng (subquery tương quan, demo 12) giữ `OPTION (MAXDOP 1)`. Query nào quá 60 s thì giảm dữ liệu và ghi chú.
- Không in mật khẩu hay chuỗi kết nối vào file, log, báo cáo.

Xoá lab khi không cần nữa: `DROP DATABASE TUNING_LAB;` (chạy với `DB=master`).

## Việc còn lại, theo thứ tự

1. Ghi một dòng `wiki/log.md` và nhắc bài trong wiki (luật: `wiki/AGENTS.md`) — phiên này không được sửa ngoài `tools/sqlplan-viewer/lesson/`.
2. Plan SVG rộng (02b, 13e…) tràn ngang trong khung, phải cuộn — có thể cho `plan2svg.py` xuống dòng khi > 5 toán tử.
3. Slide deck (`slides/`) còn dùng số liệu tổng hợp cũ (orders/customers) — dựng lại từ `assets/fig-*.svg` khi cần.
4. Đề xuất cho reconciliation-service (chưa đụng DB thật): phân trang NAPAS không lọc trạng thái vẫn scan 87.879 page dù đã đổi ORDER BY (07n) → cần index (COMPARE_ID, DETAIL_ID) phủ cột hoặc tắt row goal.

## Ràng buộc chung của repo

- Cây `infra/` dùng chung nhiều phiên: chỉ sửa file trong `tools/sqlplan-viewer/lesson/`. Không `git stash`. Không commit trừ khi
  được giao; nếu commit, bỏ `source/transcript-en.txt` ra.
- Trả lời / báo cáo bằng tiếng Việt.
