package vn.mani.sqltoolkit.db;

import java.util.List;

/**
 * Thông tin instance đọc một lần đầu phiên, dùng để quyết định query nào chạy được.
 *
 * @param engineEdition SERVERPROPERTY('EngineEdition'): 5 = Azure SQL Database, 8 = Managed Instance
 * @param databases     database ONLINE người dùng đọc được
 */
public record ServerInfo(
        String serverName,
        String productVersion,
        int majorVersion,
        String edition,
        int engineEdition,
        String versionText,
        boolean sysadmin,
        String login,
        List<String> databases) {

    public boolean isAzureSqlDatabase() {
        return engineEdition == 5;
    }
}
