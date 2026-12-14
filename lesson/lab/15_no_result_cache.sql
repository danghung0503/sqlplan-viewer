/* 15 — SQL Server cache page dữ liệu (buffer pool) và plan (plan cache), KHÔNG cache kết quả query.
   [bổ sung] Chứng minh bằng số đo:
   - cache lạnh của riêng TUNING_LAB: ALTER DATABASE … OFFLINE/ONLINE đẩy page của DB này khỏi buffer pool
     (không dùng DBCC DROPCLEANBUFFERS vì nó xoá cache cả server dùng chung);
   - chạy cùng một câu 5 lần: physical reads về 0 nhưng logical reads và CPU lần nào cũng như nhau;
   - sys.dm_os_buffer_descriptors: thứ nằm trong RAM là page của bảng;
   - sys.dm_exec_query_stats: plan được dùng lại (1 plan, execution_count = 5), reads cộng dồn 5 lần;
   - đổi dữ liệu trong transaction: lần chạy kế tiếp thấy ngay kết quả mới (không có kết quả cũ nào để trả lại). */
SET NOCOUNT ON;
USE master;
ALTER DATABASE TUNING_LAB SET OFFLINE WITH ROLLBACK IMMEDIATE;
ALTER DATABASE TUNING_LAB SET ONLINE;
USE TUNING_LAB;

DECLARE @tag NVARCHAR(40) = CONVERT(NVARCHAR(36), NEWID());
DECLARE @sql NVARCHAR(MAX) = N'/* nrc ' + @tag + N' */ SELECT @n = COUNT(*) FROM recon.TRANSACTION_COMPARE_DETAIL WHERE ORG_TRANS_AMOUNT >= 100000 OPTION (MAXDOP 1);';
DECLARE @n INT, @pages INT, @i INT = 1, @label NVARCHAR(20);

/* số page của clustered index bảng chi tiết đang nằm trong buffer pool */
DECLARE @bp NVARCHAR(MAX) = N'SELECT @p = COUNT(*) FROM sys.dm_os_buffer_descriptors b
  JOIN sys.allocation_units au ON au.allocation_unit_id = b.allocation_unit_id
  JOIN sys.partitions p ON p.hobt_id = au.container_id
  WHERE b.database_id = DB_ID() AND p.object_id = OBJECT_ID(''recon.TRANSACTION_COMPARE_DETAIL'') AND p.index_id = 1;';

PRINT '### 15p | page cua bang chi tiet trong buffer pool, ngay sau OFFLINE/ONLINE';
EXEC sys.sp_executesql @bp, N'@p INT OUTPUT', @pages OUTPUT;
PRINT CONCAT('buffer_pages=', @pages);

WHILE @i <= 5
BEGIN
    SET @label = CONCAT('15r', @i);
    PRINT CONCAT('### ', @label, ' | lan chay thu ', @i, ': cung mot cau, cung tham so');
    SET STATISTICS IO, TIME ON;
    SET STATISTICS XML ON;
    EXEC sys.sp_executesql @sql, N'@n INT OUTPUT', @n OUTPUT;
    SET STATISTICS XML OFF;
    SET STATISTICS IO, TIME OFF;
    PRINT CONCAT('result=', @n);
    EXEC sys.sp_executesql @bp, N'@p INT OUTPUT', @pages OUTPUT;
    PRINT CONCAT('buffer_pages=', @pages);
    SET @i += 1;
END

PRINT '### 15q | plan cache sau 5 lan chay';
SELECT CONCAT('plans=', COUNT(*), ' executions=', SUM(qs.execution_count),
              ' total_logical_reads=', SUM(qs.total_logical_reads),
              ' min_logical_reads=', MIN(qs.min_logical_reads), ' max_logical_reads=', MAX(qs.max_logical_reads),
              ' total_physical_reads=', SUM(qs.total_physical_reads),
              ' total_worker_time_ms=', SUM(qs.total_worker_time) / 1000)
FROM sys.dm_exec_query_stats qs
CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) t
WHERE t.text LIKE N'%nrc ' + @tag + N'%' AND t.text NOT LIKE N'%dm_exec_query_stats%';

/* đổi 1.000 dòng trong transaction rồi chạy lại đúng câu đó; ROLLBACK để dữ liệu về như cũ */
BEGIN TRAN;
UPDATE TOP (1000) recon.TRANSACTION_COMPARE_DETAIL SET ORG_TRANS_AMOUNT = 0 WHERE ORG_TRANS_AMOUNT >= 100000;
PRINT '### 15u | sau UPDATE 1.000 dong (chua commit, cung session): chay lai dung cau do';
SET STATISTICS IO, TIME ON;
SET STATISTICS XML ON;
EXEC sys.sp_executesql @sql, N'@n INT OUTPUT', @n OUTPUT;
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
PRINT CONCAT('result=', @n);
ROLLBACK;

PRINT '### 15v | sau ROLLBACK: chay lai lan nua';
SET STATISTICS IO, TIME ON;
SET STATISTICS XML ON;
EXEC sys.sp_executesql @sql, N'@n INT OUTPUT', @n OUTPUT;
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
PRINT CONCAT('result=', @n);

/* ---- Phản biện: "lần 2 nhanh vì lần 1 đã cache kết quả".
   Kiểm: đưa page ra khỏi RAM lần nữa, làm nóng page bằng một câu KHÁC (khác văn bản, khác kết quả),
   rồi chạy câu đích LẦN ĐẦU TIÊN (thẻ NEWID mới: chưa từng chạy, chưa có plan, không thể có kết quả nào trong cache).
   Thêm 3 câu với ngưỡng chưa từng dùng: mỗi câu một kết quả mới. */
USE master;
ALTER DATABASE TUNING_LAB SET OFFLINE WITH ROLLBACK IMMEDIATE;
ALTER DATABASE TUNING_LAB SET ONLINE;
USE TUNING_LAB;
DECLARE @n2 INT, @m2 DECIMAL(38,5), @pages2 INT, @k INT = 1;
DECLARE @bp2 NVARCHAR(MAX) = N'SELECT @p = COUNT(*) FROM sys.dm_os_buffer_descriptors b
  JOIN sys.allocation_units au ON au.allocation_unit_id = b.allocation_unit_id
  JOIN sys.partitions p ON p.hobt_id = au.container_id
  WHERE b.database_id = DB_ID() AND p.object_id = OBJECT_ID(''recon.TRANSACTION_COMPARE_DETAIL'') AND p.index_id = 1;';
DECLARE @tag2 NVARCHAR(40) = CONVERT(NVARCHAR(36), NEWID());
DECLARE @sql2 NVARCHAR(MAX) = N'/* nrc2 ' + @tag2 + N' */ SELECT @n = COUNT(*) FROM recon.TRANSACTION_COMPARE_DETAIL WHERE ORG_TRANS_AMOUNT >= 100000 OPTION (MAXDOP 1);';

PRINT '### 15w | lam nong page bang mot cau KHAC: MAX(DETAIL_ID) cua dong co ORG_TRANS_AMOUNT < 0';
SET STATISTICS IO, TIME ON;
SET STATISTICS XML ON;
SELECT @m2 = MAX(DETAIL_ID) FROM recon.TRANSACTION_COMPARE_DETAIL WITH (INDEX(1)) WHERE ORG_TRANS_AMOUNT < 0 OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
EXEC sys.sp_executesql @bp2, N'@p INT OUTPUT', @pages2 OUTPUT;
PRINT CONCAT('buffer_pages=', @pages2);

PRINT '### 15x | cau dich chay LAN DAU TIEN (chua tung chay, chua co plan)';
SET STATISTICS IO, TIME ON;
SET STATISTICS XML ON;
EXEC sys.sp_executesql @sql2, N'@n INT OUTPUT', @n2 OUTPUT;
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
PRINT CONCAT('result=', @n2);
SELECT CONCAT('prior_executions=', COUNT(*)) FROM sys.dm_exec_query_stats qs CROSS APPLY sys.dm_exec_sql_text(qs.sql_handle) t
WHERE t.text LIKE N'%nrc2 ' + @tag2 + N'%' AND t.text NOT LIKE N'%dm_exec_query_stats%' AND qs.execution_count > 1;

WHILE @k <= 3
BEGIN
    PRINT CONCAT('### 15k', @k, ' | nguong chua tung dung: ORG_TRANS_AMOUNT >= ', 100000 + @k * 7);
    SET @sql2 = CONCAT(N'/* nrc2 ', @tag2, N' k', @k, N' */ SELECT @n = COUNT(*) FROM recon.TRANSACTION_COMPARE_DETAIL WHERE ORG_TRANS_AMOUNT >= ', 100000 + @k * 7, N' OPTION (MAXDOP 1);');
    SET STATISTICS IO, TIME ON;
    SET STATISTICS XML ON;
    EXEC sys.sp_executesql @sql2, N'@n INT OUTPUT', @n2 OUTPUT;
    SET STATISTICS XML OFF;
    SET STATISTICS IO, TIME OFF;
    PRINT CONCAT('result=', @n2);
    SET @k += 1;
END
