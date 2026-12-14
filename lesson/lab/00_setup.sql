/* =====================================================================
   00_setup.sql — tạo database TUNING_LAB và SAO dữ liệu thật từ RECONCILIATION.
   Chạy:  DB=master ./run.sh 00_setup.sql      (~1–3 phút, phần lớn là bảng NAPAS)
   Chạy lại bao nhiêu lần cũng được: bảng trong schema recon bị xoá rồi sao lại.

   An toàn:
     - RECONCILIATION chỉ bị ĐỌC (SELECT ... INTO, WITH (NOLOCK) như chính service
       dùng, MAXDOP 1 để không giành CPU). Không tạo index, không đổi stats, không ghi.
     - Mọi index/bảng thêm cho bài lab đều nằm trong TUNING_LAB:
         recon.*  = bản sao đúng cấu trúc + đúng index gốc (lấy từ sys.indexes)
         lab.*    = bảng phụ do bài lab tạo (heap, bản sao đổi khoá…), tên index lab_*
       dbo.lab_reset xoá mọi thứ thuộc lab.* và mọi index lab_* trên recon.*.
   Bảng sao (số dòng đúng lúc viết bài, 2026-12-13):
     recon.TRANSACTION_COMPARE_DETAIL        620.004   (e-wallet, config 1, 12 lần đối soát)
     recon.TRANSACTION_VPB_DETAIL            616.603
     recon.TRANSACTION_MERCHANT_DETAIL       616.603
     recon.NAPAS_TRANSACTION_COMPARE_DETAIL  2.963.123 (NAPAS, config 2+3, 95 lần đối soát)
     recon.TRANSACTION_COMPARE / TRANSACITON_VPB / TRANSACTION_MERCHANT  107 dòng mỗi bảng
   (TRANSACITON_VPB: lỗi chính tả có thật trong schema gốc, giữ nguyên.)
   ===================================================================== */
SET NOCOUNT ON;
IF DB_ID('TUNING_LAB') IS NULL
BEGIN
    CREATE DATABASE TUNING_LAB;
    ALTER DATABASE TUNING_LAB SET RECOVERY SIMPLE;
END
GO
USE TUNING_LAB;
GO
/* Dọn bản dữ liệu sinh giả của phiên bản bài cũ (orders/customers/students). */
DROP PROCEDURE IF EXISTS dbo.sp_get_customers_without_orders, dbo.sp_get_orders_by_customer,
                         dbo.sp_get_customers_by_state_lname, dbo.sp_get_total_orders, dbo.lab_reset;
DROP FUNCTION IF EXISTS dbo.get_last_order_date, dbo.get_last_order_date_noinline, dbo.get_last_order, dbo.rnd;
DROP TABLE IF EXISTS dbo.orders, dbo.orders_heap, dbo.orders_comp, dbo.orders_by_status,
                     dbo.orders_wide, dbo.customers, dbo.students, dbo.students_20k, dbo.nums;
GO
IF SCHEMA_ID('recon') IS NULL EXEC ('CREATE SCHEMA recon');
IF SCHEMA_ID('lab') IS NULL EXEC ('CREATE SCHEMA lab');
GO
/* lab_reset: đưa mọi bảng recon.* về đúng bộ index gốc, xoá bảng phụ lab.* */
CREATE PROCEDURE dbo.lab_reset
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @sql NVARCHAR(MAX) = N'';
    SELECT @sql += N'DROP INDEX ' + QUOTENAME(i.name) + N' ON recon.' + QUOTENAME(t.name) + N';'
    FROM sys.indexes i JOIN sys.tables t ON t.object_id = i.object_id
    WHERE t.schema_id = SCHEMA_ID('recon') AND i.name LIKE 'lab[_]%';
    SELECT @sql += N'DROP TABLE lab.' + QUOTENAME(name) + N';' FROM sys.tables WHERE schema_id = SCHEMA_ID('lab');
    SELECT @sql += N'DROP FUNCTION lab.' + QUOTENAME(name) + N';' FROM sys.objects WHERE schema_id = SCHEMA_ID('lab') AND type IN ('FN','IF','TF');
    SELECT @sql += N'DROP PROCEDURE lab.' + QUOTENAME(name) + N';' FROM sys.objects WHERE schema_id = SCHEMA_ID('lab') AND type = 'P';
    EXEC sys.sp_executesql @sql;
END
GO
EXEC dbo.lab_reset;
IF EXISTS (SELECT 1 FROM sys.fulltext_indexes WHERE object_id = OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL'))
    DROP FULLTEXT INDEX ON recon.TRANSACTION_COMPARE_DETAIL;
DROP TABLE IF EXISTS recon.TRANSACTION_COMPARE_DETAIL, recon.TRANSACTION_VPB_DETAIL, recon.TRANSACTION_MERCHANT_DETAIL,
                     recon.NAPAS_TRANSACTION_COMPARE_DETAIL, recon.TRANSACTION_COMPARE, recon.TRANSACITON_VPB,
                     recon.TRANSACTION_MERCHANT;
GO
/* ------------------------------------------------------------ sao dữ liệu (chỉ đọc nguồn) */
DECLARE @t0 DATETIME2 = SYSDATETIME();
SELECT * INTO recon.TRANSACTION_COMPARE         FROM RECONCILIATION.dbo.TRANSACTION_COMPARE WITH (NOLOCK);
SELECT * INTO recon.TRANSACITON_VPB             FROM RECONCILIATION.dbo.TRANSACITON_VPB WITH (NOLOCK);
SELECT * INTO recon.TRANSACTION_MERCHANT        FROM RECONCILIATION.dbo.TRANSACTION_MERCHANT WITH (NOLOCK);
SELECT * INTO recon.TRANSACTION_COMPARE_DETAIL  FROM RECONCILIATION.dbo.TRANSACTION_COMPARE_DETAIL WITH (NOLOCK) OPTION (MAXDOP 1);
SELECT * INTO recon.TRANSACTION_VPB_DETAIL      FROM RECONCILIATION.dbo.TRANSACTION_VPB_DETAIL WITH (NOLOCK) OPTION (MAXDOP 1);
SELECT * INTO recon.TRANSACTION_MERCHANT_DETAIL FROM RECONCILIATION.dbo.TRANSACTION_MERCHANT_DETAIL WITH (NOLOCK) OPTION (MAXDOP 1);
SELECT * INTO recon.NAPAS_TRANSACTION_COMPARE_DETAIL FROM RECONCILIATION.dbo.NAPAS_TRANSACTION_COMPARE_DETAIL WITH (NOLOCK) OPTION (MAXDOP 1);
PRINT CONCAT('copy seconds: ', DATEDIFF(SECOND, @t0, SYSDATETIME()));
GO
/* ------------------------------------------------------------ index: đúng như bản gốc
   (định nghĩa lấy từ RECONCILIATION.sys.indexes / sys.index_columns ngày 2026-12-13;
    PK tự đặt tên ở bản gốc được đặt tên rõ ở đây, cấu trúc giống hệt) */
DECLARE @t0 DATETIME2 = SYSDATETIME();
ALTER TABLE recon.TRANSACTION_COMPARE  ADD CONSTRAINT PK_TRANSACTION_COMPARE  PRIMARY KEY CLUSTERED (COMPARE_ID);
ALTER TABLE recon.TRANSACITON_VPB      ADD CONSTRAINT PK_TRANSACITON_VPB      PRIMARY KEY CLUSTERED (TRANS_VPB_ID);
ALTER TABLE recon.TRANSACTION_MERCHANT ADD CONSTRAINT PK_TRANSACTION_MERCHANT PRIMARY KEY CLUSTERED (TRANS_MERCHANT_ID);
CREATE INDEX IDX_VPB_BUSINESS_DATE      ON recon.TRANSACITON_VPB (BUSINESS_DATE);
CREATE INDEX IDX_MERCHANT_BUSINESS_DATE ON recon.TRANSACTION_MERCHANT (BUSINESS_DATE);

ALTER TABLE recon.TRANSACTION_COMPARE_DETAIL ADD CONSTRAINT PK_TRANSACTION_COMPARE_DETAIL PRIMARY KEY CLUSTERED (DETAIL_ID) WITH (MAXDOP = 1);
CREATE INDEX IX_CMP_DETAIL_COMPARE   ON recon.TRANSACTION_COMPARE_DETAIL (COMPARE_ID) WITH (MAXDOP = 1);
CREATE INDEX IX_CMP_DETAIL_ORG_FT    ON recon.TRANSACTION_COMPARE_DETAIL (ORG_FT) WITH (MAXDOP = 1);
CREATE INDEX IX_CMP_DETAIL_ORG_TRACE ON recon.TRANSACTION_COMPARE_DETAIL (ORG_TRACE_CODE) WITH (MAXDOP = 1);
CREATE INDEX IX_COMPARE_STATUS_PAGE  ON recon.TRANSACTION_COMPARE_DETAIL (COMPARE_ID, RECONCILIATION_STATUS, DETAIL_ID)
    INCLUDE (TRANS_STATUS, REVERT_STATUS, VPB_DETAIL_ID, MERCHANT_DETAIL_ID) WITH (MAXDOP = 1);

ALTER TABLE recon.TRANSACTION_VPB_DETAIL      ADD CONSTRAINT PK_TRANSACTION_VPB_DETAIL      PRIMARY KEY CLUSTERED (DETAIL_ID) WITH (MAXDOP = 1);
ALTER TABLE recon.TRANSACTION_MERCHANT_DETAIL ADD CONSTRAINT PK_TRANSACTION_MERCHANT_DETAIL PRIMARY KEY CLUSTERED (DETAIL_ID) WITH (MAXDOP = 1);

ALTER TABLE recon.NAPAS_TRANSACTION_COMPARE_DETAIL ADD CONSTRAINT PK_NAPAS_CMP_DETAIL PRIMARY KEY CLUSTERED (DETAIL_ID) WITH (MAXDOP = 1);
CREATE INDEX IX_NAPAS_CMP_ORG_FT    ON recon.NAPAS_TRANSACTION_COMPARE_DETAIL (ORG_FT) WITH (MAXDOP = 1);
CREATE INDEX IX_NAPAS_CMP_HDR       ON recon.NAPAS_TRANSACTION_COMPARE_DETAIL (COMPARE_ID) WITH (MAXDOP = 1);
CREATE INDEX IX_NAPAS_CMP_ORG_TRACE ON recon.NAPAS_TRANSACTION_COMPARE_DETAIL (ORG_TRACE_CODE) WITH (MAXDOP = 1);
CREATE INDEX IX_COMPARE_STATUS_PAGE ON recon.NAPAS_TRANSACTION_COMPARE_DETAIL (COMPARE_ID, RECONCILIATION_STATUS, DETAIL_ID)
    INCLUDE (TRANS_STATUS, REVERT_STATUS, VPB_DETAIL_ID, MERCHANT_DETAIL_ID) WITH (MAXDOP = 1);
PRINT CONCAT('index seconds: ', DATEDIFF(SECOND, @t0, SYSDATETIME()));
GO
/* Full-text index trên TAG như V16__compare_detail_fulltext.sql (chỉ bảng e-wallet;
   bản NAPAS bỏ qua để setup nhanh — không demo nào cần). */
IF NOT EXISTS (SELECT 1 FROM sys.fulltext_catalogs WHERE name = 'FTC_TUNING_LAB')
    CREATE FULLTEXT CATALOG FTC_TUNING_LAB;
GO
CREATE FULLTEXT INDEX ON recon.TRANSACTION_COMPARE_DETAIL (TAG)
    KEY INDEX PK_TRANSACTION_COMPARE_DETAIL ON FTC_TUNING_LAB WITH CHANGE_TRACKING = AUTO;
GO
/* chờ full-text populate xong (tối đa ~3 phút) */
DECLARE @i INT = 0;
WHILE @i < 180 AND (FULLTEXTCATALOGPROPERTY('FTC_TUNING_LAB', 'PopulateStatus') <> 0
                    OR CAST(OBJECTPROPERTYEX(OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL'), 'TableFulltextItemCount') AS INT) = 0)
BEGIN
    WAITFOR DELAY '00:00:01'; SET @i += 1;
END
PRINT CONCAT('fulltext wait seconds: ', @i, ', items: ',
             CAST(OBJECTPROPERTYEX(OBJECT_ID('recon.TRANSACTION_COMPARE_DETAIL'), 'TableFulltextItemCount') AS INT));
GO
/* ------------------------------------------------------------ kiểm tra: số dòng + dung lượng */
SELECT t.name AS tbl,
       (SELECT SUM(p.rows) FROM sys.partitions p WHERE p.object_id = t.object_id AND p.index_id IN (0, 1)) AS row_count,
       (SELECT CAST(SUM(a.total_pages) * 8 / 1024.0 AS DECIMAL(10, 1)) FROM sys.partitions p
          JOIN sys.allocation_units a ON a.container_id = p.partition_id WHERE p.object_id = t.object_id) AS total_mb,
       (SELECT COUNT(*) FROM sys.indexes i WHERE i.object_id = t.object_id AND i.type > 0) AS index_count
FROM sys.tables t WHERE t.schema_id = SCHEMA_ID('recon')
ORDER BY row_count DESC;
SELECT name, CAST(size * 8 / 1024.0 AS DECIMAL(10, 1)) AS size_mb FROM sys.database_files;
GO
