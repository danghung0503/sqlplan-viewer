package vn.mani.sqltoolkit.db;

import java.util.Map;

import lombok.Builder;

/**
 * Tham số kết nối lấy từ dòng lệnh.
 *
 * @param server         host, host,port hoặc host\instance (như SSMS)
 * @param authentication giá trị authentication của mssql-jdbc (ActiveDirectoryPassword, ActiveDirectoryDefault…)
 * @param extraProperties thuộc tính JDBC bất kỳ, đè lên giá trị toolkit đặt
 */
@Builder
public record ConnectionOptions(
        String server,
        String user,
        String password,
        boolean integrated,
        String authentication,
        boolean encrypt,
        boolean trustServerCertificate,
        String applicationIntent,
        boolean multiSubnetFailover,
        int connectTimeoutSeconds,
        Map<String, String> extraProperties) {
}
