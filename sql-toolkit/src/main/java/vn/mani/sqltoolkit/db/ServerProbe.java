package vn.mani.sqltoolkit.db;

import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;

import org.springframework.stereotype.Component;

/** Đọc phiên bản, edition, quyền sysadmin và danh sách database. */
@Component
public class ServerProbe {

    private static final String INSTANCE_SQL = """
            SELECT CAST(SERVERPROPERTY('ServerName') AS nvarchar(256)),
                   CAST(SERVERPROPERTY('ProductVersion') AS nvarchar(128)),
                   CAST(SERVERPROPERTY('Edition') AS nvarchar(128)),
                   CAST(SERVERPROPERTY('EngineEdition') AS int),
                   @@VERSION,
                   IS_SRVROLEMEMBER('sysadmin'),
                   SUSER_SNAME()
            """;

    public ServerInfo probe(Connection connection) throws SQLException {
        try (Statement st = connection.createStatement()) {
            String name;
            String version;
            String edition;
            int engineEdition;
            String versionText;
            boolean sysadmin;
            String login;
            try (ResultSet rs = st.executeQuery(INSTANCE_SQL)) {
                rs.next();
                name = rs.getString(1);
                version = rs.getString(2);
                edition = rs.getString(3);
                engineEdition = rs.getInt(4);
                versionText = rs.getString(5);
                sysadmin = rs.getInt(6) == 1;
                login = rs.getString(7);
            }
            List<String> databases = new ArrayList<>();
            try (ResultSet rs = st.executeQuery(
                    "SELECT name FROM sys.databases WHERE state_desc = 'ONLINE' AND HAS_DBACCESS(name) = 1 ORDER BY name")) {
                while (rs.next()) {
                    databases.add(rs.getString(1));
                }
            }
            return new ServerInfo(name, version, majorVersion(version), edition, engineEdition, versionText, sysadmin, login,
                    databases);
        }
    }

    private static int majorVersion(String productVersion) {
        try {
            return Integer.parseInt(productVersion.substring(0, productVersion.indexOf('.')));
        } catch (RuntimeException e) {
            return 0;
        }
    }
}
