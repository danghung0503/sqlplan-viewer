/* 18 — Memory grant: SQL Server cấp trước một lượng bộ nhớ cố định cho Sort/Hash theo SỐ DÒNG ƯỚC LƯỢNG.
   - Ước quá cao  → cấp thừa: bộ nhớ bị giữ suốt query, query khác phải chờ (RESOURCE_SEMAPHORE).
   - Ước quá thấp → cấp thiếu: Sort/Hash tràn xuống tempdb (spill).
   Mỗi câu chạy qua sp_executesql với text gắn NEWID để có plan mới (không ăn memory grant feedback của lần chạy trước),
   trừ 18a2: chạy lại đúng text 18a1 để thấy memory grant feedback. */
SET NOCOUNT ON;
EXEC dbo.lab_reset;
DECLARE @tag NVARCHAR(40) = CONVERT(NVARCHAR(36), NEWID());
DECLARE @sql NVARCHAR(MAX), @n BIGINT;

-- Ước quá cao: biến cục bộ trong điều kiện bất đẳng thức → optimizer đoán 30 % bảng; thực tế 0 dòng khớp gần hết
SET @sql = N'/* 18a ' + @tag + N' */
DECLARE @big DECIMAL(18,5) = 999999999999;
SELECT @n = MAX(rn) FROM (
  SELECT ROW_NUMBER() OVER (ORDER BY ORG_FT, ORG_TRANS_AMOUNT) AS rn
  FROM recon.TRANSACTION_COMPARE_DETAIL WHERE ORG_TRANS_AMOUNT > @big) x
OPTION (MAXDOP 1);';
PRINT '### 18a1 | uoc qua cao: bien cuc bo ORG_TRANS_AMOUNT > @big (doan 30 %), Sort theo ORG_FT';
SET STATISTICS IO, TIME ON; SET STATISTICS XML ON;
EXEC sys.sp_executesql @sql, N'@n BIGINT OUTPUT', @n OUTPUT;
SET STATISTICS XML OFF; SET STATISTICS IO, TIME OFF;
PRINT CONCAT('rows=', @n);

PRINT '### 18a2 | chay lai dung cau 18a1 (plan cache) -> memory grant feedback';
SET STATISTICS IO, TIME ON; SET STATISTICS XML ON;
EXEC sys.sp_executesql @sql, N'@n BIGINT OUTPUT', @n OUTPUT;
SET STATISTICS XML OFF; SET STATISTICS IO, TIME OFF;

SET @sql = N'/* 18b ' + @tag + N' */
DECLARE @big DECIMAL(18,5) = 999999999999;
SELECT @n = MAX(rn) FROM (
  SELECT ROW_NUMBER() OVER (ORDER BY ORG_FT, ORG_TRANS_AMOUNT) AS rn
  FROM recon.TRANSACTION_COMPARE_DETAIL WHERE ORG_TRANS_AMOUNT > @big) x
OPTION (MAXDOP 1, RECOMPILE);';
PRINT '### 18b | cung cau + OPTION (RECOMPILE): biet gia tri @big -> uoc dung';
SET STATISTICS IO, TIME ON; SET STATISTICS XML ON;
EXEC sys.sp_executesql @sql, N'@n BIGINT OUTPUT', @n OUTPUT;
SET STATISTICS XML OFF; SET STATISTICS IO, TIME OFF;

-- Ước quá thấp: table variable không có statistics cột → ước ~787 dòng cho trạng thái '00', thực 580.201
DECLARE @t TABLE (DETAIL_ID BIGINT PRIMARY KEY, RECONCILIATION_STATUS VARCHAR(10), ORG_FT VARCHAR(200), ORG_TRANS_AMOUNT DECIMAL(18,5));
INSERT @t SELECT DETAIL_ID, RECONCILIATION_STATUS, ORG_FT, ORG_TRANS_AMOUNT FROM recon.TRANSACTION_COMPARE_DETAIL;
IF OBJECT_ID('tempdb..#t') IS NOT NULL DROP TABLE #t;
CREATE TABLE #t (DETAIL_ID BIGINT PRIMARY KEY, RECONCILIATION_STATUS VARCHAR(10), ORG_FT VARCHAR(200), ORG_TRANS_AMOUNT DECIMAL(18,5));
INSERT #t SELECT DETAIL_ID, RECONCILIATION_STATUS, ORG_FT, ORG_TRANS_AMOUNT FROM recon.TRANSACTION_COMPARE_DETAIL;

PRINT '### 18c | uoc qua thap: @t, trang thai 00 (uoc ~787, thuc 580.201), Sort theo ORG_FT';
SET STATISTICS IO, TIME ON; SET STATISTICS XML ON;
SELECT @n = MAX(rn) FROM (
  SELECT ROW_NUMBER() OVER (ORDER BY ORG_FT, ORG_TRANS_AMOUNT) AS rn
  FROM @t WHERE RECONCILIATION_STATUS = '00') x
OPTION (MAXDOP 1);
SET STATISTICS XML OFF; SET STATISTICS IO, TIME OFF;
PRINT CONCAT('rows=', @n);

PRINT '### 18d | cung cau voi #t (co statistics) -> uoc dung, cap du';
SET STATISTICS IO, TIME ON; SET STATISTICS XML ON;
SELECT @n = MAX(rn) FROM (
  SELECT ROW_NUMBER() OVER (ORDER BY ORG_FT, ORG_TRANS_AMOUNT) AS rn
  FROM #t WHERE RECONCILIATION_STATUS = '00') x
OPTION (MAXDOP 1);
SET STATISTICS XML OFF; SET STATISTICS IO, TIME OFF;
DROP TABLE #t;

PRINT '### 18s | bo nho danh cho memory grant tren server (resource semaphore, chi doc DMV)';
SELECT CONCAT('pool=', pool_id, ' target_kb=', target_memory_kb, ' total_kb=', total_memory_kb, ' max_target_kb=', max_target_memory_kb,
              ' granted_kb=', granted_memory_kb, ' grantee=', grantee_count, ' waiter=', waiter_count) AS sem
FROM sys.dm_exec_query_resource_semaphores WHERE resource_semaphore_id = 0 AND pool_id = 2;
