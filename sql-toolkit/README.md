# sql-toolkit — thu thập chẩn đoán SQL Server

Một file jar (Java 25) chạy trên Windows / macOS / Linux: kết nối một instance SQL Server, chạy First Responder Kit
(sp_Blitz, sp_BlitzFirst, sp_BlitzCache, sp_BlitzIndex, sp_BlitzLock, sp_BlitzWho, sp_BlitzBackups) và các truy vấn DMV,
rồi gom kết quả vào **một workbook Excel** (mỗi result set một sheet) + execution plan `.sqlplan` + deadlock graph `.xdl`
+ `run.log`, nén thành một file zip để gửi đi. Cùng ý tưởng với Consultant Toolkit của Brent Ozar, viết lại từ đầu,
**không cài gì lên server**: bản FRK 8.35 / 20261114 (MIT, `src/main/resources/frk/`, kèm `LICENSE.txt`) đóng gói trong jar,
mỗi phiên được tạo thành temporary procedure `#sp_Blitz…` (đổi luôn các chỗ proc gọi nhau). Phiên đóng là SQL Server tự xoá;
server không cần cài sẵn FRK, proc FRK có sẵn trên server (nếu có) không bị dùng hay sửa.

## Build

```bash
cd sql-toolkit && ./gradlew build            # → build/libs/sql-toolkit.jar
```

Máy chỉ có Nexus: đặt `dbstudio.maven.repo` / `dbstudio.plugins.repo` trong `~/.gradle/gradle.properties` (giống db-studio).

## Chạy

```bash
# SQL authentication, mật khẩu lấy từ biến môi trường (hoặc bỏ --password-env để toolkit hỏi)
java -jar sql-toolkit.jar -S sql01 -U dba --password-env SQL_PASSWORD

# Windows authentication (trên macOS / Linux là Kerberos), deep dive 2 database
java -jar sql-toolkit.jar -S sql01\INST1 -E -d Sales,HR

# Deep dive mọi database người dùng, gửi zip lên bucket bằng presigned URL
java -jar sql-toolkit.jar -S sql01,1433 -U dba --deep-dive --upload-url "https://bucket.s3…/x.zip?X-Amz-Signature=…"

java -jar sql-toolkit.jar --list-queries        # 52 query trong manifest
java -jar sql-toolkit.jar --help
```

Kết quả: `output/<server>_<yyyyMMdd_HHmmss>/` gồm `<server>_<ts>.xlsx`, `plans/*.sqlplan`, `deadlocks/*.xdl`, `run.log`,
và `output/<server>_<ts>.zip`.

- Sheet **Summary** đứng đầu: thông tin instance, login, FRK tìm thấy, thời gian chạy, từng query OK / PARTIAL / ERROR /
  SKIPPED kèm số dòng, giây, link tới sheet và lý do / lỗi.
- Ô cột plan / deadlock là link tới file (mở bằng SSMS hoặc [sqlplan-viewer](../sqlplan-viewer/)). Nội dung trùng thì
  dùng chung một file.
- Một query lỗi hay timeout không dừng cả lần chạy; kết nối rớt thì mở lại.

## Tuỳ chọn chính

| Option | Ý nghĩa |
|---|---|
| `-S` | `host`, `host,port`, `host\instance` |
| `-U` / `-P` / `--password-env` | SQL authentication |
| `-E` | Windows authentication / Kerberos |
| `--authentication` | Kiểu xác thực của mssql-jdbc (Entra ID: `ActiveDirectoryPassword`, `ActiveDirectoryDefault`…) |
| `-C`, `--no-encrypt` | Tin chứng chỉ server / tắt mã hoá |
| `--application-intent ReadOnly`, `--multi-subnet-failover` | Chạy trên secondary của AG |
| `--jdbc-property k=v` | Thuộc tính JDBC bất kỳ |
| `-d`, `--deep-dive` | Deep dive database chỉ định / mọi database người dùng |
| `--only`, `--skip` | Chọn query theo id |
| `--sample-seconds` | Thời gian sp_BlitzFirst lấy mẫu tải hiện tại (0 = bỏ) |
| `--top` | Số query mỗi kiểu sắp xếp của sp_BlitzCache |
| `--query-timeout`, `--connect-timeout`, `--max-rows`, `--max-cell-chars` | Giới hạn |
| `--frk-scripts <dir>` | Dùng bản FRK khác thay bản đóng gói: thư mục có `sp_Blitz*.sql` hoặc `Install-All-Scripts.sql` (chỉ lấy batch định nghĩa proc, bỏ stub). Vẫn tạo thành `#temp proc`, không cài |
| `--manifest <file>` | Dùng manifest riêng |
| `--no-zip`, `--upload-url` | Đóng gói / gửi kết quả |

Mặc định của các option nằm trong `src/main/resources/application.yml` (`toolkit.<tên-option>`).

## Manifest

`src/main/resources/querymanifest.json`. Muốn thêm hay sửa query: chép file ra, sửa, rồi chạy với `--manifest my.json`.

| Trường | Ý nghĩa |
|---|---|
| `id`, `sheet`, `description` | Định danh (cho `--only`), tên sheet, mô tả |
| `scope` | `SERVER` (một lần) hoặc `DATABASE` (mỗi database deep dive, chạy sau `USE [db]`) |
| `sql` | T-SQL; gọi FRK bằng `#sp_Blitz…`; token `{database}` (N'…') `{databaseName}` ([…]) `{top}` `{sampleSeconds}` |
| `requires` | Proc FRK cần có; không tạo được thì SKIPPED kèm lỗi |
| `minMajorVersion`, `excludeEngineEditions`, `requiresSysadmin` | Điều kiện chạy (EngineEdition 5 = Azure SQL Database) |
| `timeoutSeconds` | Đè timeout mặc định |
| `resultSets` | Tên sheet cho từng result set |
| `exports` | `[{ "column": "Query Plan", "type": "PLAN" \| "DEADLOCK" }]` → file riêng |
| `defaultEnabled` | `false`: chỉ chạy khi gọi bằng `--only` |

## Quyền cần

`VIEW SERVER STATE` (2022+: `VIEW SERVER PERFORMANCE STATE`), quyền đọc `msdb` cho job / backup. Không cần quyền tạo object: temporary procedure ai cũng tạo được.
Error log cần sysadmin (thiếu thì SKIPPED). Login sysadmin cho kết quả đầy đủ nhất.

## Test

`./gradlew test`: tách batch GO, thay token, manifest hợp lệ, đổi FRK sang `#temp proc` không sót lời gọi proc thật. Đã chạy thật trên SQL Server 2022 (mini PC): 52/52 query OK,
có deep dive, có tách deadlock; trên một instance sạch chưa từng cài FRK cũng 52/52 OK và sau khi chạy không còn
object `*Blitz*` nào trong mọi database.
