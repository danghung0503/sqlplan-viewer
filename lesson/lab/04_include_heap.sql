/* 04 — INCLUDE / covering index và heap + RID lookup (video 0:57:15–1:16:40).
   Query mẫu là query phân trang thật của màn hình đối soát (CompareQueryRepositoryImpl.listCompareDetail):
   một lần đối soát + một trạng thái, 50 dòng đầu theo DETAIL_ID. Index thật IX_COMPARE_STATUS_PAGE
   = (COMPARE_ID, RECONCILIATION_STATUS, DETAIL_ID) INCLUDE (TRANS_STATUS, REVERT_STATUS, VPB_DETAIL_ID, MERCHANT_DETAIL_ID). */
SET NOCOUNT ON;
EXEC dbo.lab_reset;
DECLARE @a BIGINT, @b VARCHAR(50), @c VARCHAR(50), @v BIGINT, @m BIGINT, @amt DECIMAL(18,5);
SET STATISTICS IO, TIME ON;

PRINT '### 04a | trang 1 (50 dong) cua COMPARE_ID 760, trang thai 03 -> IX_COMPARE_STATUS_PAGE phu kin';
SET STATISTICS XML ON;
SELECT TOP 50 @a = DETAIL_ID, @b = TRANS_STATUS, @c = REVERT_STATUS, @v = VPB_DETAIL_ID, @m = MERCHANT_DETAIL_ID
FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = 760 AND RECONCILIATION_STATUS = '03' ORDER BY DETAIL_ID;
SET STATISTICS XML OFF;

PRINT '### 04b | cung query, ep index chi co COMPARE_ID (IX_CMP_DETAIL_COMPARE)';
SET STATISTICS XML ON;
SELECT TOP 50 @a = DETAIL_ID, @b = TRANS_STATUS, @c = REVERT_STATUS, @v = VPB_DETAIL_ID, @m = MERCHANT_DETAIL_ID
FROM recon.TRANSACTION_COMPARE_DETAIL WITH (INDEX(IX_CMP_DETAIL_COMPARE))
WHERE COMPARE_ID = 760 AND RECONCILIATION_STATUS = '03' ORDER BY DETAIL_ID OPTION (MAXDOP 1);
SET STATISTICS XML OFF;

PRINT '### 04c | them ORG_TRANS_AMOUNT (khong nam trong index) -> key lookup cho 50 dong';
SET STATISTICS XML ON;
SELECT TOP 50 @a = DETAIL_ID, @b = TRANS_STATUS, @c = REVERT_STATUS, @v = VPB_DETAIL_ID, @m = MERCHANT_DETAIL_ID, @amt = ORG_TRANS_AMOUNT
FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = 760 AND RECONCILIATION_STATUS = '03' ORDER BY DETAIL_ID;
SET STATISTICS XML OFF;

PRINT '### 04d | nhu 04c nhung ep IX_COMPARE_STATUS_PAGE -> seek + 50 key lookup';
SET STATISTICS XML ON;
SELECT TOP 50 @a = DETAIL_ID, @b = TRANS_STATUS, @c = REVERT_STATUS, @v = VPB_DETAIL_ID, @m = MERCHANT_DETAIL_ID, @amt = ORG_TRANS_AMOUNT
FROM recon.TRANSACTION_COMPARE_DETAIL WITH (INDEX(IX_COMPARE_STATUS_PAGE))
WHERE COMPARE_ID = 760 AND RECONCILIATION_STATUS = '03' ORDER BY DETAIL_ID;
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;

PRINT '### 04s | kich thuoc: index hep vs index co INCLUDE vs clustered (page tang la)';
SELECT i.name AS idx, s.index_depth, s.page_count AS leaf_pages, CAST(s.avg_record_size_in_bytes AS DECIMAL(6,1)) AS avg_rec_bytes
FROM sys.dm_db_index_physical_stats(DB_ID(), OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL'), NULL, NULL, 'DETAILED') s
JOIN sys.indexes i ON i.object_id = s.object_id AND i.index_id = s.index_id
WHERE s.index_level = 0 AND s.alloc_unit_type_desc = 'IN_ROW_DATA' ORDER BY s.page_count;
GO
/* ---- heap + RID lookup: lab.cmp_heap = bản sao KHÔNG có clustered index, cùng index COMPARE_ID ---- */
SET NOCOUNT ON;
SELECT * INTO lab.cmp_heap FROM recon.TRANSACTION_COMPARE_DETAIL OPTION (MAXDOP 1);
CREATE INDEX lab_ix_heap_compare ON lab.cmp_heap (COMPARE_ID) WITH (MAXDOP = 1);
GO
SET NOCOUNT ON;
DECLARE @amt DECIMAL(18,5);
SET STATISTICS IO, TIME ON;
PRINT '### 04e | bang co clustered: COMPARE_ID = 922 (1.000 dong) -> seek + key lookup';
SET STATISTICS XML ON;
SELECT @amt = MAX(ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL WITH (INDEX(IX_CMP_DETAIL_COMPARE)) WHERE COMPARE_ID = 922;
SET STATISTICS XML OFF;
PRINT '### 04f | heap: COMPARE_ID = 922 -> seek + RID lookup';
SET STATISTICS XML ON;
SELECT @amt = MAX(ORG_TRANS_AMOUNT) FROM lab.cmp_heap WITH (INDEX(lab_ix_heap_compare)) WHERE COMPARE_ID = 922;
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;

PRINT '### 04r | RID = (file:page:slot) cua vai dong trong heap; khoa clustered trong index thuong';
SELECT TOP 3 d.DETAIL_ID, sys.fn_PhysLocFormatter(%%physloc%%) AS rid
FROM lab.cmp_heap d WHERE d.COMPARE_ID = 922 ORDER BY d.DETAIL_ID;
SELECT i.name, s.index_level, CAST(s.avg_record_size_in_bytes AS DECIMAL(6,1)) AS avg_rec_bytes
FROM sys.dm_db_index_physical_stats(DB_ID(), OBJECT_ID('lab.cmp_heap'), NULL, NULL, 'DETAILED') s
JOIN sys.indexes i ON i.object_id = s.object_id AND i.index_id = s.index_id WHERE s.index_level = 0 AND i.index_id > 0
UNION ALL
SELECT i.name, s.index_level, CAST(s.avg_record_size_in_bytes AS DECIMAL(6,1))
FROM sys.dm_db_index_physical_stats(DB_ID(), OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL'), 2, NULL, 'DETAILED') s
JOIN sys.indexes i ON i.object_id = s.object_id AND i.index_id = s.index_id WHERE s.index_level = 0;
EXEC dbo.lab_reset;
