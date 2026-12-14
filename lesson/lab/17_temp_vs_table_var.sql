/* 17 — #temp table và @table variable: lưu ở đâu, khác nhau gì khi truy xuất. [bổ sung]
   Đo trên cùng 620.004 dòng (DETAIL_ID, COMPARE_ID, RECONCILIATION_STATUS, ORG_TRANS_AMOUNT) nạp vào #t và @t:
   - nơi lưu: page cấp phát trong tempdb (sys.dm_db_task_space_usage) và object thật trong tempdb.sys.tables;
   - statistics: #t có auto-create stats, @t không có;
   - ước số dòng khi lọc theo trạng thái → join chọn khác nhau;
   - transaction: ROLLBACK hoàn tác #t, không hoàn tác @t. */
SET NOCOUNT ON;
EXEC dbo.lab_reset;
IF OBJECT_ID('tempdb..#t') IS NOT NULL DROP TABLE #t;
DECLARE @start DATETIME = DATEADD(SECOND, -1, GETDATE());
DECLARE @p0 BIGINT, @p1 BIGINT, @n INT, @d DATETIME, @x DECIMAL(38,5);
CREATE TABLE #t (DETAIL_ID BIGINT PRIMARY KEY, COMPARE_ID BIGINT, RECONCILIATION_STATUS VARCHAR(10), ORG_TRANS_AMOUNT DECIMAL(18,5));
DECLARE @t TABLE (DETAIL_ID BIGINT PRIMARY KEY, COMPARE_ID BIGINT, RECONCILIATION_STATUS VARCHAR(10), ORG_TRANS_AMOUNT DECIMAL(18,5));

SELECT @p0 = user_objects_alloc_page_count FROM sys.dm_db_task_space_usage WHERE session_id = @@SPID AND request_id = CURRENT_REQUEST_ID();
PRINT '### 17a | INSERT 620.004 dong vao #t';
SET STATISTICS IO, TIME ON;
SET STATISTICS XML ON;
INSERT #t (DETAIL_ID, COMPARE_ID, RECONCILIATION_STATUS, ORG_TRANS_AMOUNT)
SELECT DETAIL_ID, COMPARE_ID, RECONCILIATION_STATUS, ORG_TRANS_AMOUNT FROM recon.TRANSACTION_COMPARE_DETAIL;
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
SELECT @p1 = user_objects_alloc_page_count FROM sys.dm_db_task_space_usage WHERE session_id = @@SPID AND request_id = CURRENT_REQUEST_ID();
PRINT CONCAT('tempdb_pages=', @p1 - @p0);

PRINT '### 17b | INSERT 620.004 dong vao @t';
SET STATISTICS IO, TIME ON;
SET STATISTICS XML ON;
INSERT @t (DETAIL_ID, COMPARE_ID, RECONCILIATION_STATUS, ORG_TRANS_AMOUNT)
SELECT DETAIL_ID, COMPARE_ID, RECONCILIATION_STATUS, ORG_TRANS_AMOUNT FROM recon.TRANSACTION_COMPARE_DETAIL;
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
SELECT @p0 = user_objects_alloc_page_count FROM sys.dm_db_task_space_usage WHERE session_id = @@SPID AND request_id = CURRENT_REQUEST_ID();
PRINT CONCAT('tempdb_pages=', @p0 - @p1);

PRINT '### 17c | loc trang thai 01 trong #t roi join lai bang chi tiet lay ngay giao dich';
SET STATISTICS IO, TIME ON;
SET STATISTICS XML ON;
SELECT @n = COUNT(*), @d = MAX(d.ORG_TRANS_DATE)
FROM #t t JOIN recon.TRANSACTION_COMPARE_DETAIL d ON d.DETAIL_ID = t.DETAIL_ID
WHERE t.RECONCILIATION_STATUS = '01' OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;

PRINT '### 17d | cung cau voi @t';
SET STATISTICS IO, TIME ON;
SET STATISTICS XML ON;
SELECT @n = COUNT(*), @d = MAX(d.ORG_TRANS_DATE)
FROM @t t JOIN recon.TRANSACTION_COMPARE_DETAIL d ON d.DETAIL_ID = t.DETAIL_ID
WHERE t.RECONCILIATION_STATUS = '01' OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;

PRINT '### 17e | trang thai 00 (580.201 dong, 94 %) voi #t';
SET STATISTICS IO, TIME ON;
SET STATISTICS XML ON;
SELECT @n = COUNT(*), @d = MAX(d.ORG_TRANS_DATE)
FROM #t t JOIN recon.TRANSACTION_COMPARE_DETAIL d ON d.DETAIL_ID = t.DETAIL_ID
WHERE t.RECONCILIATION_STATUS = '00' OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;

PRINT '### 17f | trang thai 00 voi @t';
SET STATISTICS IO, TIME ON;
SET STATISTICS XML ON;
SELECT @n = COUNT(*), @d = MAX(d.ORG_TRANS_DATE)
FROM @t t JOIN recon.TRANSACTION_COMPARE_DETAIL d ON d.DETAIL_ID = t.DETAIL_ID
WHERE t.RECONCILIATION_STATUS = '00' OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;

PRINT '### 17o | object trong tempdb tao tu luc bat dau demo: ten, so dong, so statistics';
SELECT CONCAT('obj=', CASE WHEN o.name LIKE '#t[_]%' THEN '#t' ELSE o.name END,
              ' rows=', SUM(p.rows), ' stats=', (SELECT COUNT(*) FROM tempdb.sys.stats s WHERE s.object_id = o.object_id),
              ' auto_stats=', (SELECT COUNT(*) FROM tempdb.sys.stats s WHERE s.object_id = o.object_id AND s.auto_created = 1))
FROM tempdb.sys.tables o JOIN tempdb.sys.partitions p ON p.object_id = o.object_id AND p.index_id IN (0, 1)
WHERE o.create_date >= @start
GROUP BY o.name, o.object_id
HAVING SUM(p.rows) = 620004;

PRINT '### 17r | BEGIN TRAN; xoa dong trang thai 01 o ca hai; ROLLBACK';
BEGIN TRAN;
DELETE #t WHERE RECONCILIATION_STATUS = '01';
DELETE @t WHERE RECONCILIATION_STATUS = '01';
ROLLBACK;
SELECT @n = COUNT(*) FROM #t; PRINT CONCAT('temp_rows_after_rollback=', @n);
SELECT @n = COUNT(*) FROM @t; PRINT CONCAT('var_rows_after_rollback=', @n);
DROP TABLE #t;
