# Tuning query trong SQL Server: outline bộ slide

Nguồn: video YouTube `8vQU73xVUGw`, "SQL Server Indexes & Query Tuning | Execution Plans, Procedures, UDFs" (≈5 giờ 58 phút, 1 324 Câu).
Viết từ câu gốc tiếng Anh (phụ đề), có đối chiếu bản dịch VietAudio. Mốc thời gian lấy từ `start_ms` của Câu, ghi dạng h:mm:ss vì video dài hơn 1 giờ.

Quy ước:
- Không ghi chú gì: video nói đúng như vậy.
- **[bổ sung]**: kiến thức ngoài video, do người soạn thêm vào.
- **[tái dựng]**: video đọc câu lệnh bằng lời, không hiện nguyên văn trong phụ đề. Câu lệnh được dựng lại theo đúng tên bảng / cột / giá trị giảng viên đọc, nên cần đối chiếu màn hình video trước khi đưa lên slide.

Dữ liệu dùng trong video: CSDL `SQL V8` (sau đó là `retail DB`), bảng `orders(order_id, order_date, order_customer_id, order_status)` có 68 883 dòng, `customers` có 12 435 dòng, `students` có 64 919 dòng (sinh bằng script). Công cụ: SQL Server 2019 và Azure Data Studio.

---

## A. Các chương theo mạch bài giảng

| # | Bắt đầu | Chương | Nội dung chính |
|---|---|---|---|
| 1 | 0:00:00 | Mở đầu, cài đặt | Chuyển từ MySQL sang SQL Server 2019/2022 cho phần tuning, kết nối qua Azure Data Studio, tạo database, nói 80% nội dung là index |
| 2 | 0:05:31 | Index là gì, B-tree | Không có index thì quét toàn bảng (linear search, dữ liệu gấp đôi thì thời gian gấp đôi). Có index thì đi theo B-tree: root → index node → leaf (data page), tìm nhị phân, khoảng log₂1000 ≈ 10 bước |
| 3 | 0:14:58 | Tạo bảng, khoá chính sinh ra clustered index | Import CSV vào `orders_temp`, tạo `orders` có PRIMARY KEY, PK tự tạo index **unique clustered** |
| 4 | 0:23:15 | Seek và scan, đọc estimated plan | `WHERE order_id = 45` cho Clustered Index **Seek**, `WHERE order_customer_id = 45` cho Clustered Index **Scan**; so chi phí CPU/IO ước tính; "predicate" là điều kiện WHERE; scan có thể tốt hơn khi phải lấy phần lớn bảng |
| 5 | 0:33:52 | Non-clustered index và key lookup | Cấu trúc riêng chứa cột khoá + khoá clustered; Index Seek + **Key Lookup**; `COUNT(*)` / chỉ lấy `order_id` thì không cần lookup |
| 6 | 0:57:15 | INCLUDE, heap, RID lookup | `INCLUDE (order_status)` bỏ được key lookup; cột include không dùng để seek; bỏ clustered index thì bảng thành **heap**, lookup đổi thành **RID Lookup** (chậm hơn, chiếm 80% chi phí) |
| 7 | 1:09:48 | Unique index, chi phí ghi, độ chọn lọc | Unique nhanh hơn non-unique; index làm INSERT chậm (bulk insert thì drop rồi tạo lại index); index chỉ hiệu quả trên cột có nhiều giá trị khác nhau (ví dụ gender) |
| 8 | 1:18:16 | Demo: index trên `order_status` | `'COMPLETE'` trả 22 899 dòng nên ra Table Scan; `'UNKNOWN'` ước tính 1 dòng nên ra Seek + RID Lookup; clustered index trên `order_status` thì Seek |
| 9 | 1:25:59 | Bẫy `SELECT *` | Covering index đủ 4 cột; ai đó `ALTER TABLE ADD order_amount` thì `SELECT *` lại sinh key lookup. Nên liệt kê tên cột |
| 10 | 1:31:04 | Clustered index chi tiết | Sắp xếp vật lý trên đĩa nên mỗi bảng chỉ có một; lỗi khi tạo cái thứ hai; `sp_helpindex`; không DROP INDEX được khi index đang thực thi PK, phải `ALTER TABLE … DROP CONSTRAINT` |
| 11 | 1:48:18 | Composite index, thứ tự cột | Clustered `(order_customer_id, order_id)`: lọc cột đầu → seek; chỉ lọc cột thứ hai → scan; thứ tự trong WHERE không quan trọng |
| 12 | 2:02:55 | Demo `customers`: (first, last name), LIKE | Lọc chỉ last name thì scan; kế hoạch thay đổi theo số dòng ước tính (Smith ≈4 626 / Perez 23); `LIKE 'Mega%'` seek, `'%Mega'` scan; key lookup chiếm 97% |
| 13 | 2:25:31 | SARGability | Bọc cột có index trong hàm thì thành non-sargable và chuyển sang scan; viết lại bằng `LIKE '8324%'`: logical reads 55 → 2 |
| 14 | 2:38:28 | Đọc execution plan | Thứ tự logic FROM→JOIN→WHERE→GROUP BY→HAVING→SELECT→ORDER BY; predicate pushdown (68 883 → 53 853 dòng); toán tử vật lý; % chi phí; độ dày mũi tên; gợi ý missing index; estimated / actual; `SET SHOWPLAN_ALL ON` |
| 15 | 3:10:20 | Optimizer tự sửa query | HAVING trên cột city được đẩy xuống WHERE; `TOP 3` thành **Top N Sort**; đổi `HAVING COUNT(*) > 100` thành `> 10` thì thứ tự Sort/Filter đổi |
| 16 | 3:27:07 | Ba kiểu join vật lý | Hash Match (build/probe), Nested Loops (bảng nhỏ), Merge Join (hai phía đã sắp theo cột join, tạo non-clustered index để thấy Merge) |
| 17 | 3:48:26 | Aggregate: hash và stream | Hash Match Aggregate khi chưa sắp xếp; tạo index trên `customer_city` thì thành **Stream Aggregate** |
| 18 | 3:58:06 | Viết lại query: subquery tương quan và CTE | Bảng `students`: subquery tương quan mất 8,7 s, cost 1046,7, có Lazy Spool và Parallelism; CTE mất 0,056 s, cost 1,4 |
| 19 | 4:13:07 | Statistics | `sp_helpstats`, stats tự tạo khi cột xuất hiện trong WHERE, `DBCC SHOW_STATISTICS`, density, histogram ≤ 200 bước, cách ra con số ước tính 5,47; ngưỡng tự cập nhật 20% + 500; `UPDATE STATISTICS … WITH FULLSCAN` |
| 20 | 4:47:00 | Stored procedure | Không tham số / 1 / 2 / nhiều tham số vào, `ALTER`, `DROP`, INSERT qua procedure, tham số OUTPUT |
| 21 | 5:31:22 | User-defined function | Hàm hệ thống; scalar UDF `dbo.get_last_order_date` (gọi theo từng dòng); table-valued function; procedure và function khác nhau |

---

## B. Đề xuất 16 slide

### Slide 1. Vì sao tuning trên SQL Server, và vì sao bắt đầu từ index
- Khoá học chuyển từ MySQL sang SQL Server 2019/2022 cho phần tối ưu. Câu lệnh gần như giống nhau, nhưng plan và tài liệu của SQL Server tốt hơn (0:00:14).
- Giảng viên nói nội dung tối ưu "80% là index" (0:04:30).
- Công cụ trong video: SQL Server và Azure Data Studio, xem **Estimated Plan** và Plan Tree (CPU/IO cost).
- Dữ liệu mẫu: `orders` 68 883 dòng, `customers` 12 435 dòng.
- *Hình:* ảnh chụp Azure Data Studio có nút Estimated Plan.

### Slide 2. Index hoạt động thế nào: B-tree
- Không có index thì phải quét hết. Với 1 triệu đơn, tìm một `order_id` có thể phải đọc cả 1 triệu dòng, dữ liệu gấp đôi thì thời gian gấp đôi (0:07:23).
- B-tree gồm root node, các nút trung gian (index node) và leaf node chứa dữ liệu dạng data page, sắp tăng dần (0:10:12).
- Ví dụ 1 000 bản ghi: 1–500 / 501–1000, rồi 1–250 / 251–500, … Ở mỗi bước bỏ được một nửa, tối đa khoảng log₂1024 = 10 bước (0:12:56).
- *Hình:* sơ đồ B-tree 3 tầng với khoảng 1–125 ở leaf, mũi tên đường tìm khoá 68.

### Slide 3. Khoá chính tạo sẵn clustered index
- ```sql
  CREATE TABLE orders (order_id INT, order_date DATETIME, order_customer_id INT,
                       order_status VARCHAR(45), PRIMARY KEY (order_id));
  INSERT INTO orders SELECT * FROM orders_temp;
  ```
  **[tái dựng]** (0:18:59)
- PRIMARY KEY nghĩa là duy nhất, không NULL, và tự sinh index **unique clustered** (0:21:26).
- `SELECT * FROM orders` trả về theo thứ tự `order_id` vì dữ liệu được sắp vật lý theo khoá.
- Xem index: `EXEC sp_helpindex 'orders';` (0:47:48)

### Slide 4. Seek và scan
- `SELECT * FROM orders WHERE order_id = 45;` cho **Clustered Index Seek** (0:25:23).
- `SELECT * FROM orders WHERE order_customer_id = 45;` cho **Clustered Index Scan** (0:27:18).
- Thấy chữ "Seek" là đang dùng index (đi theo B-tree); "Scan" là đọc lần lượt.
- Chi phí ước tính trong Plan Tree: scan có CPU ≈ 0,07 và IO ≈ 0,24, seek thấp hơn nhiều (0:29:00, số đọc theo lời giảng viên).
- Seek không phải lúc nào cũng thắng: nếu cần 9 000 trên 10 000 dòng thì scan một lượt tốt hơn (0:31:27).
- *Hình:* hai plan đặt cạnh nhau kèm ô CPU/IO cost.

### Slide 5. Non-clustered index và key lookup
- Mỗi bảng chỉ có một clustered index nhưng có thể có nhiều non-clustered index. Non-clustered là **cấu trúc riêng**, chứa cột khoá cộng khoá clustered (0:36:15).
- ```sql
  CREATE NONCLUSTERED INDEX ix_orders_customer_id ON orders (order_customer_id);
  SELECT * FROM orders WHERE order_customer_id = 123;   -- 8 dòng
  ```
  **[tái dựng tên index]** Plan: Index Seek + **Key Lookup** + Nested Loops (0:49:05).
- Không cần lookup khi index đã đủ cột: `SELECT COUNT(*) …` và `SELECT order_id …` (0:51:34, 0:53:47).
- Cần lookup khi lấy cột ngoài index: `SELECT order_id, order_status …` (0:55:34).
- Đánh đổi: tốn thêm dung lượng, và lookup có chi phí riêng (0:44:17).
- *Hình:* sơ đồ hai cấu trúc (bảng clustered theo `order_id`, index theo `customer_id` → trỏ `order_id`), giống hình Employee/LastName mà video dùng (0:42:33).

### Slide 6. INCLUDE, heap và RID lookup
- ```sql
  CREATE NONCLUSTERED INDEX ix_orders_customer_id ON orders (order_customer_id)
  INCLUDE (order_status);
  ```
  Sau đó `SELECT order_id, order_status … WHERE order_customer_id = 123` không còn lookup (0:58:10–1:00:10).
- Cột include **không** dùng để seek: `WHERE order_status = 'COMPLETE'` vẫn ra Index Scan (1:00:21).
- Khoá clustered tự nằm trong mọi non-clustered index. Include thêm nhiều cột làm index to ra, chỉ include khi cần (1:01:07).

- Drop clustered index thì bảng thành **heap**: không có thứ tự, mỗi dòng được định vị bằng RID (1:06:27).
- Cùng query `SELECT order_id … WHERE order_customer_id = 123`: trước đó không cần lookup, giờ phải **RID Lookup**, chiếm khoảng 80% chi phí plan (1:04:38).
- RID lookup chậm hơn key lookup (1:08:28). *Hình:* plan trước/sau khi drop clustered index.

### Slide 7. Chọn cột nào để đánh index
- Index nên đặt trên cột có **nhiều giá trị khác nhau** (selective). Ví dụ `gender` với 50% là F thì seek không có lợi (1:15:00).
- Demo: index trên `order_status` (9 giá trị). `'COMPLETE'` trả 22 899 dòng nên optimizer chọn **Table Scan**. `'UNKNOWN'` ước tính 1 dòng nên chọn Seek + RID Lookup (1:20:14–1:21:51).
- Cùng cột đó nhưng là clustered index thì Seek, vì không phải lookup (1:24:09).
- Unique index nhanh hơn non-unique vì dừng ngay khi gặp kết quả đầu tiên (1:11:41).
- Index làm INSERT chậm. Với bulk insert: drop index, nạp dữ liệu, rồi tạo lại (1:13:12).

### Slide 8. Composite index: thứ tự cột quyết định
- ```sql
  CREATE CLUSTERED INDEX ix_orders_customer_id_order_id_comp
      ON orders (order_customer_id, order_id);
  ```
  **[tái dựng tên index]** (1:53:22)
- `WHERE order_customer_id = 5` cho Seek. `WHERE order_id = 5` cho **Scan**. `WHERE order_id = 36472 AND order_customer_id = 5` cho Seek, vì thứ tự trong WHERE không quan trọng (1:55:38–1:59:04).
- Quy tắc trong video: phải lọc trên **cột đầu tiên** của index thì mới seek được.
- Ví dụ `customers (customer_fname, customer_lname)`: chỉ lọc `lname = 'Smith'` thì scan, lọc `fname = 'Ann'` (37 dòng) thì Seek + Key Lookup (2:06:23–2:10:25).
- *Hình:* bảng dữ liệu sắp theo (customer_id, order_id), tô màu cột đầu.

### Slide 9. Optimizer chọn plan theo số dòng ước tính
- Cùng một query, chỉ đổi giá trị lọc là plan đổi:
  - `lname = 'Smith'` ước tính 4 626 dòng: quét clustered index.
  - `lname = 'Perez'` ước tính 23 dòng: scan non-clustered rồi key lookup (2:07:51–2:09:38).
  - `fname LIKE 'Mega%'` ước tính 39 dòng: Index Seek + Key Lookup, lookup chiếm **97%**. `LIKE 'Me%'` ước tính 99 dòng: Clustered Index Scan (2:12:05–2:14:56).
- `LIKE '%mega'` (wildcard ở đầu) luôn là scan (2:15:09).
- Đọc plan **từ phải sang trái, từ trên xuống** (2:13:08).

### Slide 10. SARGability: đừng bọc cột có index trong hàm
- Một điều kiện là *sargable* khi engine dùng được index để tăng tốc (2:26:39).
- Index trên `customer_street`. Lọc trực tiếp `= '8324 Little Common'` cho Index Seek (2:30:23).
- Bọc cột trong hàm để tách số nhà (ví dụ **[bổ sung]** `LEFT(customer_street, CHARINDEX(' ', customer_street) - 1) = '8324'`; video không đọc tên hàm) cho Index Scan, **55 logical reads** (2:32:02–2:34:50).
- Viết lại: `WHERE customer_street LIKE '8324%'` cho Index Seek, **2 logical reads**, CPU/elapsed giảm rõ (2:35:20).
- Đo bằng `SET STATISTICS IO, TIME ON;` rồi xem tab Messages.
- *Hình:* hai plan cạnh nhau kèm số logical reads 55 → 2.

### Slide 11. Đọc execution plan
- Query mẫu: số đơn theo thành phố, bỏ `'PENDING_PAYMENT'`, `HAVING COUNT(*) > 10`, `ORDER BY total DESC`. Kết quả Caguas 19 871, Chicago 1 150, Brooklyn 1 023 (2:41:52–2:45:00).
- **Predicate pushdown:** WHERE được áp ngay khi đọc đĩa, `orders` chỉ trả 53 853 / 68 883 dòng (2:50:03).
- Toán tử vật lý trong plan: Hash Match (join), Hash Match Aggregate, Compute Scalar, Filter (= HAVING), Sort. Ưu tiên xem các toán tử có % chi phí cao (41%, 27%, 22%).
- Mũi tên dày nghĩa là nhiều dữ liệu chảy qua. Gợi ý "missing index" **không nên tạo mù quáng**, có thể làm chậm hơn (2:54:38–2:55:56).
- Estimated và Actual: 562 so với 553 dòng (3:02:23). `SET SHOWPLAN_ALL ON` cho plan dạng chữ.
- SQL Server không cho dùng alias `total` trong HAVING (MySQL thì cho), phải viết `HAVING COUNT(*) > 10` (2:59:32).
- *Hình:* plan có chú thích từng toán tử.

### Slide 12. Join, aggregate và optimizer tự thay đổi plan
- **Hash Match:** build bảng băm từ bảng nhỏ (`customers`), probe bằng bảng lớn (`orders`). Dùng khi dữ liệu chưa sắp, tốn bộ nhớ (3:28:19).
- **Nested Loops:** mỗi dòng bên A duyệt mọi dòng bên B (20 × 30 = 600). Chỉ hợp khi cả hai phía nhỏ, ví dụ `WHERE o.order_customer_id IN (1,…,10)` (3:33:58).
- **Merge Join:** hai phía đã sắp theo cột join, chỉ cần một lượt. Tạo `NONCLUSTERED INDEX … ON orders(order_customer_id) INCLUDE (order_status)` thì Hash đổi sang Merge (3:38:41–3:46:13).
- **Aggregate:** Hash Match Aggregate khi chưa sắp. Thêm index trên `customer_city` thì thành **Stream Aggregate** (3:48:26–3:56:54).
- `TOP 3` tạo **Top N Sort**, không sắp toàn bộ 562 dòng (3:15:17). Đổi `> 100` thành `> 10` thì thứ tự Sort/Filter đảo (3:22:59).
- *Hình:* ba sơ đồ nhỏ cho Hash / Nested Loops / Merge.

### Slide 13. Cách viết query: subquery tương quan và CTE
- Đề bài: tìm học sinh sinh vào ngày muộn nhất của năm sinh đó (bảng `students`, 64 919 dòng).
- Cách chậm: subquery tương quan có `GROUP BY` chạy lại cho **mỗi dòng** **[tái dựng]**:
  ```sql
  SELECT * FROM students s
  WHERE s.dob IN (SELECT MAX(sp.dob) FROM students sp
                  WHERE YEAR(sp.dob) = YEAR(s.dob) GROUP BY YEAR(sp.dob))
  ORDER BY s.dob;
  ```
  Kết quả 8,7 s, cost 1046,7, scan count 8 415, 25 503 493 logical reads, có **Lazy Spool** và **Parallelism** (4:05:10–4:11:48).
- Cách nhanh: tính trước bằng CTE rồi join **[tái dựng]**:
  ```sql
  WITH cte AS (SELECT YEAR(dob) AS yr, MAX(dob) AS dob FROM students GROUP BY YEAR(dob))
  SELECT * FROM students s JOIN cte c ON s.dob = c.dob;
  ```
  Kết quả 175 dòng, 0,056 s, cost 1,4, 596 logical reads, CPU 44 ms (4:08:10–4:12:23).
- *Hình:* hai plan và bảng số liệu trước/sau.

### Slide 14. Statistics: optimizer ước tính số dòng thế nào
- `EXEC sp_helpstats 'orders';`: stats tự có cho cột index/PK và **tự tạo khi cột xuất hiện trong WHERE** (4:19:13–4:21:33).
- `DBCC SHOW_STATISTICS ('orders', order_customer_id);` cho 68 883 dòng, sample toàn bộ, histogram **153 bước** (tối đa 200), density = 1 / 12 405 ≈ 8,06×10⁻⁵ (4:24:12–4:27:33).
- Đọc histogram: RANGE_HI_KEY, EQ_ROWS, RANGE_ROWS, DISTINCT_RANGE_ROWS, AVG_RANGE_ROWS. Ví dụ khoảng 1–71 có 380 dòng / 69 khách, khoảng 5,5 dòng/khách.
- `WHERE order_customer_id = 5897`: khoảng 5821–6248 có 2 325 dòng / 425 khách nên **ước tính 5,47** dòng, thực tế **16**. Với 4969 (là RANGE_HI_KEY) thì ước tính 10 = thực tế 10 (4:34:48–4:38:13).
- Stats tự cập nhật khi khoảng **20% + 500** dòng thay đổi. Cập nhật tay: `UPDATE STATISTICS orders WITH FULLSCAN;`. Có thể `ALTER DATABASE … SET AUTO_CREATE_STATISTICS OFF` nhưng không nên (4:43:07–4:45:30).
- *Hình:* histogram bậc thang (equi-height), đánh dấu bucket chứa 5897.

### Slide 15. Stored procedure và UDF (phần phụ của video)
- Procedure: `CREATE PROCEDURE sp_get_customers_without_orders AS BEGIN … LEFT JOIN … WHERE o.order_id IS NULL END;` rồi `EXEC …`, trả 30 khách (4:53:15–4:57:24).
- Tham số: `@customer_id INT`, `@customer_state VARCHAR(10), @customer_lname VARCHAR(20)`, tham số `OUTPUT`: `DECLARE @orders_count INT; EXEC sp_get_total_orders @customer_id = 8, @total_orders = @orders_count OUTPUT;` (5:21:21–5:29:13).
- Scalar UDF `dbo.get_last_order_date(@customer_id INT) RETURNS DATE`. Gọi trong `SELECT` trên `customers` thì hàm chạy **cho từng dòng** trong 12 435 dòng (5:45:02–5:46:42).
- TVF: `RETURNS TABLE AS RETURN SELECT TOP 1 … ORDER BY order_date DESC`, gọi `SELECT * FROM dbo.get_last_order(5)` (5:49:04).
- Liên hệ tuning **[bổ sung]**: scalar UDF trong SELECT/WHERE thường bị gọi theo từng dòng và cản song song hoá (SQL Server 2019 có scalar UDF inlining), nên ưu tiên inline TVF hoặc JOIN.

### Slide 16 (cuối). Checklist tuning thực dụng (rút từ video)
1. Bật **Estimated/Actual Plan** và `SET STATISTICS IO, TIME ON`. So logical reads, không so cảm giác.
2. Thấy **Scan** trên cột đang lọc: kiểm tra có index không, và có lọc đúng **cột đầu** của composite index không.
3. Thấy **Key Lookup / RID Lookup** chiếm % lớn: dùng covering index (`INCLUDE`) hoặc bớt cột trong SELECT.
4. **Không dùng `SELECT *`**: thêm cột vào bảng có thể làm hỏng covering index âm thầm.
5. Giữ điều kiện **sargable**: không bọc cột index trong hàm, không để `%` ở đầu `LIKE`.
6. Chỉ đánh index cột **chọn lọc cao**. Cột ít giá trị (status, gender) thì optimizer vẫn chọn scan.
7. Bảng nên có clustered index. Heap thì lookup thành RID lookup, chậm hơn.
8. Nghi ngờ **gợi ý missing index**: xem xét trước khi tạo, vì index làm chậm INSERT (bulk load: drop, nạp, tạo lại).
9. Viết lại subquery tương quan có aggregate bằng **CTE/JOIN tính trước**. Dấu hiệu là Lazy Spool và Parallelism bất thường.
10. Estimated lệch xa Actual: xem `DBCC SHOW_STATISTICS`, cân nhắc `UPDATE STATISTICS … WITH FULLSCAN`.
11. Không cố ép một plan "chuẩn": optimizer đổi join (Hash/Merge/Nested Loops), aggregate (Hash/Stream) và thứ tự toán tử theo thống kê. Việc của người viết là cho nó index và stats tốt.
