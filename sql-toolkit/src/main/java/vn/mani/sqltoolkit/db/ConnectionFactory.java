package vn.mani.sqltoolkit.db;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.SQLException;
import java.util.Properties;

import org.springframework.boot.info.BuildProperties;
import org.springframework.stereotype.Component;

import lombok.RequiredArgsConstructor;

/** Mở kết nối mssql-jdbc từ {@link ConnectionOptions}; tên server kiểu SSMS (host,port / host\instance). */
@Component
@RequiredArgsConstructor
public class ConnectionFactory {

    private final BuildProperties buildProperties;

    public Connection open(ConnectionOptions options) throws SQLException {
        Properties props = new Properties();
        String server = options.server();
        int comma = server.lastIndexOf(',');
        if (comma > 0) {
            props.setProperty("portNumber", server.substring(comma + 1).trim());
            server = server.substring(0, comma);
        }
        int slash = server.indexOf('\\');
        if (slash > 0) {
            props.setProperty("instanceName", server.substring(slash + 1));
            server = server.substring(0, slash);
        }
        props.setProperty("serverName", server.equals(".") || server.equalsIgnoreCase("(local)") ? "localhost" : server);
        props.setProperty("databaseName", "master");
        props.setProperty("applicationName", "sql-toolkit " + buildProperties.getVersion());
        props.setProperty("encrypt", String.valueOf(options.encrypt()));
        props.setProperty("trustServerCertificate", String.valueOf(options.trustServerCertificate()));
        props.setProperty("loginTimeout", String.valueOf(options.connectTimeoutSeconds()));
        props.setProperty("multiSubnetFailover", String.valueOf(options.multiSubnetFailover()));
        if (options.applicationIntent() != null) {
            props.setProperty("applicationIntent", options.applicationIntent());
        }
        if (options.integrated()) {
            props.setProperty("integratedSecurity", "true");
            if (!System.getProperty("os.name", "").toLowerCase().startsWith("windows")) {
                props.setProperty("authenticationScheme", "JavaKerberos");
            }
        }
        if (options.authentication() != null) {
            props.setProperty("authentication", options.authentication());
        }
        if (options.user() != null) {
            props.setProperty("user", options.user());
        }
        if (options.password() != null) {
            props.setProperty("password", options.password());
        }
        if (options.extraProperties() != null) {
            options.extraProperties().forEach(props::setProperty);
        }
        return DriverManager.getConnection("jdbc:sqlserver://", props);
    }
}
