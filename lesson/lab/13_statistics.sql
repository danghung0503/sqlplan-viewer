/* 13 — Statistics trên cột thật (video 4:13:07–4:45:00).
   COMPARE_ID: 12 giá trị, lệch cực mạnh (4 dòng … 500.000 dòng) -> histogram và ước tính dễ thấy.
   Mọi thay đổi stats chỉ trên bản sao recon.* trong TUNING_LAB; cuối file xoá stats tự sinh. */
SET NOCOUNT ON;
EXEC dbo.lab_reset;
DECLARE @sql NVARCHAR(MAX) = N'';
SELECT @sql += N'DROP STATISTICS recon.TRANSACTION_COMPARE_DETAIL.' + QUOTENAME(name) + N';'
FROM sys.stats WHERE object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') AND auto_created = 1;
EXEC sys.sp_executesql @sql;
/* bắt đầu từ trạng thái xác định: stats của mọi index quét đủ (như ngay sau CREATE INDEX), bộ đếm thay đổi = 0 */
UPDATE STATISTICS recon.TRANSACTION_COMPARE_DETAIL WITH FULLSCAN, MAXDOP = 1;

PRINT '### 13a | stats hien co: moi index mot bo, chua co stats cot ORG_TRANS_DATE';
SELECT s.name, s.auto_created, sp.rows, sp.rows_sampled, sp.steps
FROM sys.stats s CROSS APPLY sys.dm_db_stats_properties(s.object_id, s.stats_id) sp
WHERE s.object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') ORDER BY s.stats_id;
DECLARE @n INT;
SELECT @n = COUNT(*) FROM recon.TRANSACTION_COMPARE_DETAIL WHERE ORG_TRANS_DATE >= '2026-07-13' AND ORG_TRANS_DATE < '2026-07-14' OPTION (MAXDOP 1);
PRINT '### 13b | sau mot query loc ORG_TRANS_DATE: stats tu sinh _WA_Sys_ (lay mau)';
SELECT s.name, s.auto_created, sp.rows, sp.rows_sampled, sp.steps
FROM sys.stats s CROSS APPLY sys.dm_db_stats_properties(s.object_id, s.stats_id) sp
WHERE s.object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') ORDER BY s.stats_id;

PRINT '### 13c | DBCC SHOW_STATISTICS IX_CMP_DETAIL_COMPARE: header + density';
DBCC SHOW_STATISTICS ('recon.TRANSACTION_COMPARE_DETAIL', IX_CMP_DETAIL_COMPARE) WITH STAT_HEADER, NO_INFOMSGS;
DBCC SHOW_STATISTICS ('recon.TRANSACTION_COMPARE_DETAIL', IX_CMP_DETAIL_COMPARE) WITH DENSITY_VECTOR, NO_INFOMSGS;

PRINT '### 13h | toan bo histogram COMPARE_ID';
SELECT step_number, range_high_key, range_rows, equal_rows, distinct_range_rows
FROM sys.dm_db_stats_histogram(OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL'),
    (SELECT stats_id FROM sys.stats WHERE object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') AND name = 'IX_CMP_DETAIL_COMPARE'))
ORDER BY step_number;

PRINT '### 13d | histogram RECONCILIATION_STATUS (stats cua IX_COMPARE_STATUS_PAGE chi co cot dau) -> tao stats cot';
CREATE STATISTICS lab_st_status ON recon.TRANSACTION_COMPARE_DETAIL (RECONCILIATION_STATUS) WITH FULLSCAN;
SELECT step_number, range_high_key, range_rows, equal_rows
FROM sys.dm_db_stats_histogram(OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL'),
    (SELECT stats_id FROM sys.stats WHERE object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') AND name = 'lab_st_status'))
ORDER BY step_number;
GO
SET NOCOUNT ON;
DECLARE @n BIGINT, @amt DECIMAL(18,5);
SET STATISTICS IO, TIME ON;
PRINT '### 13e | COMPARE_ID = 752 (hang so): uoc tinh tu histogram (EQ_ROWS)';
SET STATISTICS XML ON;
SELECT @amt = SUM(ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = 752 OPTION (RECOMPILE);
SET STATISTICS XML OFF;
PRINT '### 13f | COMPARE_ID lay tu header bang JOIN (khong biet gia tri luc bien dich) -> dung density';
SET STATISTICS XML ON;
SELECT @amt = SUM(d.ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL d
WHERE d.COMPARE_ID IN (SELECT MAX(COMPARE_ID) FROM recon.TRANSACTION_COMPARE WHERE CONFIG_ID = 1 AND BUSINESS_DATE = '20260213' GROUP BY BUSINESS_DATE)
OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
PRINT '### 13m | nhu 13f nhung ngay 20260212 -> header tro toi COMPARE_ID 760 (500.000 dong)';
SET STATISTICS XML ON;
SELECT @amt = SUM(d.ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL d
WHERE d.COMPARE_ID IN (SELECT MAX(COMPARE_ID) FROM recon.TRANSACTION_COMPARE WHERE CONFIG_ID = 1 AND BUSINESS_DATE = '20260212' GROUP BY BUSINESS_DATE)
OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
PRINT '### 13n | bien cuc bo @v = 752 (khong sniff duoc) -> uoc theo density = 620.004 / 12';
DECLARE @v BIGINT = 752;
SET STATISTICS XML ON;
SELECT @amt = SUM(d.ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL d WHERE d.COMPARE_ID = @v OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
PRINT '### 13j | cung yeu cau, service resolve COMPARE_ID truoc roi gui IN (752) -> uoc tinh dung';
SET STATISTICS XML ON;
SELECT @amt = SUM(d.ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL d WHERE d.COMPARE_ID IN (752) OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
GO
/* 13i — plan tham số hoá dùng lại (parameter sniffing) [bổ sung].
   Câu lệnh mang một chú thích NEWID() để mỗi lần chạy lab là một mục plan cache mới
   (không dùng DBCC FREEPROCCACHE: lệnh đó xoá cache của cả server dùng chung). */
SET NOCOUNT ON;
DECLARE @q NVARCHAR(MAX) = N'/* run ' + CONVERT(NVARCHAR(36), NEWID()) + N' */ SELECT @amt = SUM(ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = @cid OPTION (MAXDOP 1);';
DECLARE @amt DECIMAL(18,5);
SET STATISTICS IO, TIME ON;
PRINT '### 13i | lan 1: @cid = 752 (4 dong) -> bien dich plan seek + lookup';
SET STATISTICS XML ON;
EXEC sys.sp_executesql @q, N'@cid BIGINT, @amt DECIMAL(18,5) OUTPUT', 752, @amt OUTPUT;
SET STATISTICS XML OFF;
PRINT '### 13k | lan 2: @cid = 760 (500.000 dong) -> dung lai plan cua 752';
SET STATISTICS XML ON;
EXEC sys.sp_executesql @q, N'@cid BIGINT, @amt DECIMAL(18,5) OUTPUT', 760, @amt OUTPUT;
SET STATISTICS XML OFF;
PRINT '### 13l | 760 voi OPTION (RECOMPILE) -> plan rieng (scan)';
SET STATISTICS XML ON;
SELECT @amt = SUM(ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = 760 OPTION (RECOMPILE, MAXDOP 1);
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
SELECT cp.usecounts, LEFT(st.text, 30) AS text_start FROM sys.dm_exec_cached_plans cp CROSS APPLY sys.dm_exec_sql_text(cp.plan_handle) st
WHERE st.text LIKE N'(@cid BIGINT%' AND st.text LIKE N'%' + SUBSTRING(@q, 8, 36) + N'%';
GO
/* Ngưỡng tự cập nhật [bổ sung]: từ compat 130 dùng MIN(500 + 20% n, SQRT(1000 n)).
   UPDATE rồi ROLLBACK: dữ liệu không đổi nhưng bộ đếm thay đổi VẪN tăng. */
SET NOCOUNT ON;
PRINT '### 13g | nguong auto update: modification_counter (UPDATE 25.000 dong trong transaction roi ROLLBACK)';
SELECT 620004 AS n, 500 + 0.2 * 620004 AS old_threshold, CAST(SQRT(1000.0 * 620004) AS INT) AS new_threshold;
BEGIN TRAN;
UPDATE TOP (25000) recon.TRANSACTION_COMPARE_DETAIL SET COMPARE_ID = COMPARE_ID + 0 WHERE COMPARE_ID = 760;
ROLLBACK;
SELECT s.name, sp.rows, sp.rows_sampled, sp.steps, sp.modification_counter
FROM sys.stats s CROSS APPLY sys.dm_db_stats_properties(s.object_id, s.stats_id) sp
WHERE s.object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') AND s.name = 'IX_CMP_DETAIL_COMPARE';
GO
SET NOCOUNT ON;
DECLARE @amt DECIMAL(18,5);
SET STATISTICS IO, TIME ON;
PRINT '### 13v | bien dich lai COMPARE_ID = 752: vuot nguong -> stats tu cap nhat (LAY MAU) truoc khi uoc tinh';
SET STATISTICS XML ON;
SELECT @amt = SUM(ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = 752 OPTION (RECOMPILE);
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
SELECT s.name, sp.rows, sp.rows_sampled, sp.steps, sp.modification_counter
FROM sys.stats s CROSS APPLY sys.dm_db_stats_properties(s.object_id, s.stats_id) sp
WHERE s.object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') AND s.name = 'IX_CMP_DETAIL_COMPARE';
PRINT '### 13vh | histogram sau khi tu cap nhat lay mau';
SELECT step_number, range_high_key, range_rows, equal_rows FROM sys.dm_db_stats_histogram(OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL'),
    (SELECT stats_id FROM sys.stats WHERE object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') AND name = 'IX_CMP_DETAIL_COMPARE')) ORDER BY step_number;
UPDATE STATISTICS recon.TRANSACTION_COMPARE_DETAIL IX_CMP_DETAIL_COMPARE WITH FULLSCAN;
SET STATISTICS IO, TIME ON;
PRINT '### 13w | sau UPDATE STATISTICS ... WITH FULLSCAN: COMPARE_ID = 752';
SET STATISTICS XML ON;
SELECT @amt = SUM(ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = 752 OPTION (RECOMPILE);
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
GO
SET NOCOUNT ON;
PRINT '### 13u | _WA_Sys tren ORG_TRANS_DATE: lay mau vs FULLSCAN';
SELECT s.name, sp.rows, sp.rows_sampled, sp.steps FROM sys.stats s CROSS APPLY sys.dm_db_stats_properties(s.object_id, s.stats_id) sp
WHERE s.object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') AND s.auto_created = 1;
DECLARE @st SYSNAME = (SELECT name FROM sys.stats WHERE object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') AND auto_created = 1);
EXEC (N'UPDATE STATISTICS recon.TRANSACTION_COMPARE_DETAIL ' + @st + N' WITH FULLSCAN');
SELECT s.name, sp.rows, sp.rows_sampled, sp.steps FROM sys.stats s CROSS APPLY sys.dm_db_stats_properties(s.object_id, s.stats_id) sp
WHERE s.object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') AND s.auto_created = 1;
/* dọn: xoá stats tự sinh + stats lab để demo sau bắt đầu sạch */
DECLARE @sql NVARCHAR(MAX) = N'';
SELECT @sql += N'DROP STATISTICS recon.TRANSACTION_COMPARE_DETAIL.' + QUOTENAME(name) + N';'
FROM sys.stats WHERE object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') AND (auto_created = 1 OR name LIKE 'lab[_]%');
EXEC sys.sp_executesql @sql;
UPDATE STATISTICS recon.TRANSACTION_COMPARE_DETAIL WITH FULLSCAN, MAXDOP = 1;   -- trả về trạng thái quét đủ cho demo sau
EXEC dbo.lab_reset;
