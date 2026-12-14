/* 01 — Page 8 KB và B-tree thật trên dữ liệu RECONCILIATION (bản sao recon.* trong TUNING_LAB).
   Video: 0:05:31 (B-tree), 0:14:58 (PRIMARY KEY sinh clustered index). [bổ sung]: DMV + DBCC PAGE.
   Chỉ in khoá (DETAIL_ID), offset, kích thước — không in giá trị cột nghiệp vụ. */
SET NOCOUNT ON;
EXEC dbo.lab_reset;
GO
/* lab.page_state: header + slot array của một page (DBCC PAGE style 1, WITH TABLERESULTS).
   rec_type lấy từ byte đầu của record: 0 = PRIMARY, 6 = GHOST_DATA (dòng đã xoá, chờ dọn). */
CREATE PROCEDURE lab.page_state @f INT, @p INT, @tag VARCHAR(20), @key_tbl NVARCHAR(200) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    CREATE TABLE #pg (ParentObject NVARCHAR(400), [Object] NVARCHAR(400), Field NVARCHAR(400), VALUE NVARCHAR(4000));
    INSERT #pg EXEC ('DBCC PAGE(''TUNING_LAB'', ' + @f + ', ' + @p + ', 1) WITH TABLERESULTS, NO_INFOMSGS');
    SELECT @tag AS state,
           MAX(CASE WHEN Field = 'm_pageId' THEN VALUE END) AS m_pageId,
           MAX(CASE WHEN Field = 'm_prevPage' THEN VALUE END) AS m_prevPage,
           MAX(CASE WHEN Field = 'm_nextPage' THEN VALUE END) AS m_nextPage,
           MAX(CASE WHEN Field = 'm_level' THEN VALUE END) AS m_level,
           MAX(CASE WHEN Field = 'm_slotCnt' THEN VALUE END) AS m_slotCnt,
           MAX(CASE WHEN Field = 'm_ghostRecCnt' THEN VALUE END) AS m_ghostRecCnt,
           MAX(CASE WHEN Field = 'm_freeCnt' THEN VALUE END) AS m_freeCnt,
           MAX(CASE WHEN Field = 'm_freeData' THEN VALUE END) AS m_freeData
    FROM #pg WHERE ParentObject LIKE 'PAGE HEADER%';
    /* mỗi slot: số slot, offset (thập phân), độ dài, loại record */
    WITH s AS (
        SELECT ParentObject, MIN(VALUE) AS first_line
        FROM #pg WHERE ParentObject LIKE 'Slot %, Offset %' AND VALUE LIKE '0000000000000000:%'
        GROUP BY ParentObject
    )
    SELECT @tag AS state,
           CAST(SUBSTRING(ParentObject, 6, CHARINDEX(',', ParentObject) - 6) AS INT) AS slot,
           CONVERT(INT, CONVERT(VARBINARY(4), RIGHT('00000000' + SUBSTRING(ParentObject, CHARINDEX('0x', ParentObject) + 2,
                   CHARINDEX(',', ParentObject, CHARINDEX('0x', ParentObject)) - CHARINDEX('0x', ParentObject) - 2), 8), 2)) AS offset_byte,
           CAST(SUBSTRING(ParentObject, CHARINDEX('Length ', ParentObject) + 7,
                CHARINDEX(',', ParentObject, CHARINDEX('Length ', ParentObject)) - CHARINDEX('Length ', ParentObject) - 7) AS INT) AS length_byte,
           (CONVERT(INT, CONVERT(VARBINARY(1), SUBSTRING(first_line, 21, 2), 2)) & 14) / 2 AS rec_type
    INTO #slots FROM s;
    IF @key_tbl IS NULL
        SELECT state, slot, offset_byte, length_byte, rec_type FROM #slots ORDER BY slot;
    ELSE
    BEGIN
        /* ghép khoá DETAIL_ID theo (page, slot) — chỉ khoá, không cột nghiệp vụ */
        DECLARE @sql NVARCHAR(MAX) = N'SELECT s.state, s.slot, s.offset_byte, s.length_byte, s.rec_type, k.DETAIL_ID
            FROM #slots s LEFT JOIN (SELECT pl.slot_id, d.DETAIL_ID FROM ' + @key_tbl + N' d
            CROSS APPLY sys.fn_PhysLocCracker(%%physloc%%) pl WHERE pl.file_id = @f AND pl.page_id = @p) k
            ON k.slot_id = s.slot ORDER BY s.slot;';
        EXEC sys.sp_executesql @sql, N'@f INT, @p INT', @f, @p;
    END
END
GO
SET NOCOUNT ON;
PRINT '### 01a | index cua bang that (giong RECONCILIATION)';
SELECT i.name AS idx, i.type_desc, i.is_unique,
       STUFF((SELECT ',' + c.name FROM sys.index_columns ic JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
              WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 0 ORDER BY ic.key_ordinal FOR XML PATH('')), 1, 1, '') AS keys,
       ISNULL(STUFF((SELECT ',' + c.name FROM sys.index_columns ic JOIN sys.columns c ON c.object_id = ic.object_id AND c.column_id = ic.column_id
              WHERE ic.object_id = i.object_id AND ic.index_id = i.index_id AND ic.is_included_column = 1 FOR XML PATH('')), 1, 1, ''), '-') AS included
FROM sys.indexes i WHERE i.object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL') AND i.type IN (1, 2)
ORDER BY i.index_id;

PRINT '### 01b | physical stats: depth, pages per level';
SELECT OBJECT_NAME(s.object_id) AS tbl, i.name AS idx, s.index_level, s.page_count, s.record_count,
       CAST(s.avg_record_size_in_bytes AS DECIMAL(7,1)) AS avg_rec_bytes,
       CAST(s.avg_page_space_used_in_percent AS DECIMAL(5,1)) AS pct_full, s.index_depth
FROM sys.dm_db_index_physical_stats(DB_ID(), NULL, NULL, NULL, 'DETAILED') s
JOIN sys.indexes i ON i.object_id = s.object_id AND i.index_id = s.index_id
WHERE s.object_id IN (OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL'), OBJECT_ID('recon.NAPAS_TRANSACTION_COMPARE_DETAIL'))
  AND s.alloc_unit_type_desc = 'IN_ROW_DATA'
  AND i.name IN ('PK_TRANSACTION_COMPARE_DETAIL', 'IX_CMP_DETAIL_COMPARE', 'IX_COMPARE_STATUS_PAGE', 'PK_NAPAS_CMP_DETAIL')
ORDER BY tbl, s.index_id, s.index_level DESC;

PRINT '### 01c | root page of PK_TRANSACTION_COMPARE_DETAIL (sys.dm_db_page_info)';
DECLARE @file INT, @page INT;
SELECT @file = allocated_page_file_id, @page = allocated_page_page_id
FROM sys.dm_db_database_page_allocations(DB_ID(), OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL'), 1, NULL, 'DETAILED')
WHERE page_type_desc = 'INDEX_PAGE' AND page_level = (SELECT MAX(page_level) FROM sys.dm_db_database_page_allocations(
      DB_ID(), OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL'), 1, NULL, 'DETAILED') WHERE page_type_desc = 'INDEX_PAGE');
SELECT page_id, page_level, page_type_desc, slot_count AS entries, free_bytes
FROM sys.dm_db_page_info(DB_ID(), @file, @page, 'DETAILED');

PRINT '### 01d | leaf pages: key range per page (fn_PhysLocCracker)';
WITH leaf AS (
    SELECT pl.page_id, MIN(d.DETAIL_ID) AS lo, MAX(d.DETAIL_ID) AS hi, COUNT(*) AS rows_on_page
    FROM recon.TRANSACTION_COMPARE_DETAIL d CROSS APPLY sys.fn_PhysLocCracker(%%physloc%%) pl
    WHERE d.DETAIL_ID <= 200
    GROUP BY pl.page_id
)
SELECT TOP (4) page_id, lo, hi, rows_on_page FROM leaf ORDER BY lo;

PRINT '### 01p | page la chua DETAIL_ID 1000: header + slot array';
SELECT @file = pl.file_id, @page = pl.page_id
FROM recon.TRANSACTION_COMPARE_DETAIL d CROSS APPLY sys.fn_PhysLocCracker(%%physloc%%) pl WHERE d.DETAIL_ID = 1000;
EXEC lab.page_state @file, @page, 'real', N'recon.TRANSACTION_COMPARE_DETAIL';

PRINT '### 01e | seek on PK touches one page per level';
SET STATISTICS IO, TIME ON;
SET STATISTICS XML ON;
SELECT DETAIL_ID, COMPARE_ID, RECONCILIATION_STATUS FROM recon.TRANSACTION_COMPARE_DETAIL WHERE DETAIL_ID = 1000;
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
GO
/* ------------------------------------------------------------------------------------
   01g — Xoá trong page: ghost record, ghost cleanup, compaction. [bổ sung, đính chính]
   Làm trên lab.page_demo = 2.000 dòng đầu của recon.TRANSACTION_COMPARE_DETAIL (cùng cấu trúc,
   PK clustered DETAIL_ID) để không chạm bảng sao chính. */
SET NOCOUNT ON;
SELECT TOP (2000) * INTO lab.page_demo FROM recon.TRANSACTION_COMPARE_DETAIL ORDER BY DETAIL_ID;
ALTER TABLE lab.page_demo ADD CONSTRAINT lab_pk_page_demo PRIMARY KEY CLUSTERED (DETAIL_ID);
DECLARE @f INT, @p INT, @k1 BIGINT, @k2 BIGINT, @k3 BIGINT, @i INT = 0;
SELECT @f = pl.file_id, @p = pl.page_id FROM lab.page_demo d CROSS APPLY sys.fn_PhysLocCracker(%%physloc%%) pl WHERE d.DETAIL_ID = 1000;
/* ba khoá ở slot 5, 10, 15 của page */
SELECT @k1 = MAX(CASE WHEN pl.slot_id = 5 THEN d.DETAIL_ID END), @k2 = MAX(CASE WHEN pl.slot_id = 10 THEN d.DETAIL_ID END),
       @k3 = MAX(CASE WHEN pl.slot_id = 15 THEN d.DETAIL_ID END)
FROM lab.page_demo d CROSS APPLY sys.fn_PhysLocCracker(%%physloc%%) pl WHERE pl.file_id = @f AND pl.page_id = @p;
PRINT CONCAT('### 01g0 | truoc khi xoa; xoa slot 5,10,15 = DETAIL_ID ', @k1, ',', @k2, ',', @k3);
EXEC lab.page_state @f, @p, 'g0_before', N'lab.page_demo';

BEGIN TRAN;
DELETE lab.page_demo WHERE DETAIL_ID IN (@k1, @k2, @k3);
PRINT '### 01g1 | trong transaction, sau DELETE (chua commit)';
EXEC lab.page_state @f, @p, 'g1_deleted_open_tran', N'lab.page_demo';
ROLLBACK;
PRINT '### 01g2 | sau ROLLBACK';
EXEC lab.page_state @f, @p, 'g2_rolled_back', N'lab.page_demo';

DELETE lab.page_demo WHERE DETAIL_ID IN (@k1, @k2, @k3);   -- lần này commit (autocommit)
PRINT '### 01g3 | ngay sau DELETE da commit';
EXEC lab.page_state @f, @p, 'g3_committed', N'lab.page_demo';
/* chờ tiến trình nền ghost cleanup (thường vài giây); một lượt scan giúp page được xếp hàng dọn */
WHILE @i < 60 AND (SELECT ghost_rec_count FROM sys.dm_db_page_info(DB_ID(), @f, @p, 'DETAILED')) > 0
BEGIN
    SELECT @k1 = COUNT(*) FROM lab.page_demo WITH (INDEX(1));
    WAITFOR DELAY '00:00:01'; SET @i += 1;
END
PRINT CONCAT('### 01g4 | sau ghost cleanup (cho ', @i, ' s)');
EXEC lab.page_state @f, @p, 'g4_after_cleanup', N'lab.page_demo';

/* compaction: chèn lại một khoá đã xoá (thuộc đúng page này) với dòng dài hơn chỗ trống liền ở cuối page.
   Tổng chỗ trống (m_freeCnt) đủ nhưng không liền -> SQL Server dồn dòng (compact) rồi ghi. */
SET IDENTITY_INSERT lab.page_demo ON;
INSERT lab.page_demo (DETAIL_ID, COMPARE_ID, VPB_DETAIL_ID, MERCHANT_DETAIL_ID, RECONCILIATION_STATUS, TRANS_STATUS, TAG,
                      REVERT_STATUS, ORG_FT, ORG_TRANS_AMOUNT, ORG_TRANS_DATE, ORG_TRACE_CODE)
SELECT DETAIL_ID, COMPARE_ID, VPB_DETAIL_ID, MERCHANT_DETAIL_ID, RECONCILIATION_STATUS, TRANS_STATUS, TAG + N' ' + TAG,
       REVERT_STATUS, ORG_FT, ORG_TRANS_AMOUNT, ORG_TRANS_DATE, ORG_TRACE_CODE
FROM recon.TRANSACTION_COMPARE_DETAIL WHERE DETAIL_ID = (SELECT MIN(v) FROM (VALUES (@k2)) x(v));
SET IDENTITY_INSERT lab.page_demo OFF;
PRINT '### 01g5 | sau khi chen lai 1 dong dai (compaction)';
EXEC lab.page_state @f, @p, 'g5_after_insert', N'lab.page_demo';
GO
/* 01h — heap: dòng xoá để lại slot rỗng (offset 0) thay vì ghost. [bổ sung] */
SET NOCOUNT ON;
SELECT TOP (2000) * INTO lab.heap_demo FROM recon.TRANSACTION_COMPARE_DETAIL ORDER BY DETAIL_ID;
DECLARE @f INT, @p INT, @k BIGINT;
SELECT TOP 1 @f = pl.file_id, @p = pl.page_id FROM lab.heap_demo d CROSS APPLY sys.fn_PhysLocCracker(%%physloc%%) pl ORDER BY pl.page_id;
SELECT @k = d.DETAIL_ID FROM lab.heap_demo d CROSS APPLY sys.fn_PhysLocCracker(%%physloc%%) pl
WHERE pl.file_id = @f AND pl.page_id = @p AND pl.slot_id = 3;
PRINT '### 01h0 | heap truoc khi xoa';
EXEC lab.page_state @f, @p, 'h0_before';
DELETE lab.heap_demo WHERE DETAIL_ID = @k;
PRINT '### 01h1 | heap sau khi xoa slot 3';
EXEC lab.page_state @f, @p, 'h1_deleted';
SELECT 'h1_slots_listed' AS state, COUNT(*) AS n FROM lab.heap_demo d CROSS APPLY sys.fn_PhysLocCracker(%%physloc%%) pl
WHERE pl.file_id = @f AND pl.page_id = @p;
GO
EXEC dbo.lab_reset;
