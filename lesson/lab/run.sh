#!/usr/bin/env bash
# Chạy một file .sql trên SQL Server của mini PC (container devops-mssql), không in mật khẩu.
#   ./run.sh 01_seek_scan.sql            -> in kết quả ra stdout
#   DB=master ./run.sh 00_setup.sql      -> chọn database (mặc định TUNING_LAB)
# Biến: HOST (mặc định hungdv@100.97.90.55), CONTAINER (devops-mssql), SQLCMD_OPTS (thêm cờ sqlcmd).
set -euo pipefail
HOST=${HOST:-hungdv@100.97.90.55}
CONTAINER=${CONTAINER:-devops-mssql}
DB=${DB:-TUNING_LAB}
f=${1:?file .sql}
# Mật khẩu sa lấy từ biến môi trường MSSQL_SA_PASSWORD bên trong container, không đi qua máy này.
ssh "$HOST" "docker exec -i $CONTAINER bash -c 'SQLCMDPASSWORD=\"\$MSSQL_SA_PASSWORD\" /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -C -b -d $DB -y 0 -w 65535 ${SQLCMD_OPTS:-} -i /dev/stdin'" < "$f"
