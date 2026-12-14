/* 14 — Stored procedure, scalar UDF, inline TVF trên dữ liệu thật (video 4:45:00–5:50:00).
   TRANS_DATE_DDMMYYYY của VPB_DETAIL là chuỗi 'dd/MM/yyyy' -> bài toán đổi chuỗi sang ngày rất hay gặp. */
SET NOCOUNT ON;
EXEC dbo.lab_reset;
GO
/* Procedure: trang chi tiết như màn hình đối soát (tham số hoá) */
CREATE PROCEDURE lab.usp_compare_page @compareId BIGINT, @status VARCHAR(50), @page INT = 0, @size INT = 50
AS
BEGIN
    SET NOCOUNT ON;
    SELECT COUNT(*) AS n, MAX(x.DETAIL_ID) AS last_id FROM (
        SELECT DETAIL_ID FROM recon.TRANSACTION_COMPARE_DETAIL
        WHERE COMPARE_ID = @compareId AND RECONCILIATION_STATUS = @status
        ORDER BY DETAIL_ID OFFSET @page * @size ROWS FETCH NEXT @size ROWS ONLY) x;
END
GO
CREATE PROCEDURE lab.usp_compare_amount @compareId BIGINT, @total DECIMAL(18,5) OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SELECT @total = SUM(ORG_TRANS_AMOUNT) FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = @compareId;
END
GO
/* Scalar UDF đổi 'dd/MM/yyyy' -> DATE. Bản _noinline ép SQL Server gọi từng dòng như trước 2019. */
CREATE FUNCTION lab.fn_ddmmyyyy (@s VARCHAR(10)) RETURNS DATE
AS BEGIN RETURN TRY_CONVERT(DATE, @s, 103); END
GO
CREATE FUNCTION lab.fn_ddmmyyyy_noinline (@s VARCHAR(10)) RETURNS DATE WITH INLINE = OFF
AS BEGIN RETURN TRY_CONVERT(DATE, @s, 103); END
GO
/* Inline TVF: số dòng + số tiền theo trạng thái của một lần đối soát */
CREATE FUNCTION lab.tvf_compare_summary (@compareId BIGINT) RETURNS TABLE
AS RETURN
    SELECT RECONCILIATION_STATUS, COUNT(*) AS n, SUM(ORG_TRANS_AMOUNT) AS amount
    FROM recon.TRANSACTION_COMPARE_DETAIL WHERE COMPARE_ID = @compareId GROUP BY RECONCILIATION_STATUS;
GO
SET NOCOUNT ON;
PRINT '### 14m | inline_type cua hai UDF (sys.sql_modules)';
SELECT OBJECT_NAME(object_id) AS fn, is_inlineable, inline_type FROM sys.sql_modules
WHERE object_id IN (OBJECT_ID('lab.fn_ddmmyyyy'), OBJECT_ID('lab.fn_ddmmyyyy_noinline'));
DECLARE @t DECIMAL(18,5);
SET STATISTICS IO, TIME ON;
PRINT '### 14p | procedure trang chi tiet: COMPARE_ID 931, trang thai 01';
SET STATISTICS XML ON;
EXEC lab.usp_compare_page 931, '01';
SET STATISTICS XML OFF;
PRINT '### 14q | procedure tham so OUTPUT, lan dau COMPARE_ID 752 (plan cho 4 dong)';
SET STATISTICS XML ON;
EXEC lab.usp_compare_amount 752, @t OUTPUT;
SET STATISTICS XML OFF;
PRINT '### 14r | cung procedure, COMPARE_ID 760 -> dung lai plan cua 752 (sniffing)';
SET STATISTICS XML ON;
EXEC lab.usp_compare_amount 760, @t OUTPUT;
SET STATISTICS XML OFF;
PRINT '### 14s | EXEC ... WITH RECOMPILE cho 760';
SET STATISTICS XML ON;
EXEC lab.usp_compare_amount 760, @t OUTPUT WITH RECOMPILE;
SET STATISTICS XML OFF;
SELECT CAST(@t AS BIGINT) AS total_760_check;

PRINT '### 14a | scalar UDF (inline, mac dinh tu 2019) tren 616.603 dong VPB';
SET STATISTICS XML ON;
SELECT COUNT(*) FROM recon.TRANSACTION_VPB_DETAIL WHERE lab.fn_ddmmyyyy(TRANS_DATE_DDMMYYYY) = '2026-07-13' OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
PRINT '### 14b | scalar UDF INLINE = OFF (goi tung dong)';
SET STATISTICS XML ON;
SELECT COUNT(*) FROM recon.TRANSACTION_VPB_DETAIL WHERE lab.fn_ddmmyyyy_noinline(TRANS_DATE_DDMMYYYY) = '2026-07-13' OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
PRINT '### 14c | viet thang bieu thuc, khong UDF';
SET STATISTICS XML ON;
SELECT COUNT(*) FROM recon.TRANSACTION_VPB_DETAIL WHERE TRY_CONVERT(DATE, TRANS_DATE_DDMMYYYY, 103) = '2026-07-13' OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
PRINT '### 14f | khong doi chuoi: so sanh chuoi dung dinh dang (13/07/2026)';
SET STATISTICS XML ON;
SELECT COUNT(*) FROM recon.TRANSACTION_VPB_DETAIL WHERE TRANS_DATE_DDMMYYYY = '13/07/2026' OPTION (MAXDOP 1);
SET STATISTICS XML OFF;
PRINT '### 14d | inline TVF: SELECT * FROM lab.tvf_compare_summary(779)';
SET STATISTICS XML ON;
SELECT * FROM lab.tvf_compare_summary(779);
SET STATISTICS XML OFF;
PRINT '### 14e | inline TVF voi CROSS APPLY cho moi header config 1';
SET STATISTICS XML ON;
SELECT h.COMPARE_ID, s.RECONCILIATION_STATUS, s.n FROM recon.TRANSACTION_COMPARE h CROSS APPLY lab.tvf_compare_summary(h.COMPARE_ID) s
WHERE h.CONFIG_ID = 1 ORDER BY h.COMPARE_ID, s.RECONCILIATION_STATUS;
SET STATISTICS XML OFF;
SET STATISTICS IO, TIME OFF;
EXEC dbo.lab_reset;
