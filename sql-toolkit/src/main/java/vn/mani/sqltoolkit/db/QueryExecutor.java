package vn.mani.sqltoolkit.db;

import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;
import java.sql.SQLWarning;
import java.sql.Statement;
import java.sql.Timestamp;
import java.sql.Types;
import java.util.ArrayList;
import java.util.HexFormat;
import java.util.List;

import org.springframework.stereotype.Component;

import lombok.extern.slf4j.Slf4j;

/**
 * Chạy một batch T-SQL, đọc mọi result set (proc FRK trả nhiều bảng). Lỗi giữa chừng vẫn giữ các bảng đã đọc trong {@code into}.
 */
@Slf4j
@Component
public class QueryExecutor {

    public void execute(Connection connection, String sql, int timeoutSeconds, int maxRows, List<ResultTable> into)
            throws SQLException {
        try (Statement st = connection.createStatement()) {
            st.setQueryTimeout(timeoutSeconds);
            boolean isResultSet = st.execute(sql);
            while (true) {
                if (isResultSet) {
                    try (ResultSet rs = st.getResultSet()) {
                        into.add(read(rs, maxRows));
                    }
                } else if (st.getUpdateCount() == -1) {
                    break;
                }
                isResultSet = st.getMoreResults();
            }
            logMessages(st.getWarnings());
        }
    }

    /** Chạy batch không lấy kết quả (USE, script cài đặt). */
    public void run(Connection connection, String sql, int timeoutSeconds) throws SQLException {
        execute(connection, sql, timeoutSeconds, 0, new ArrayList<>());
    }

    private static ResultTable read(ResultSet rs, int maxRows) throws SQLException {
        ResultSetMetaData meta = rs.getMetaData();
        int count = meta.getColumnCount();
        List<String> columns = new ArrayList<>(count);
        int[] types = new int[count];
        for (int i = 1; i <= count; i++) {
            String label = meta.getColumnLabel(i);
            columns.add(label == null || label.isBlank() ? "Column " + i : label);
            types[i - 1] = meta.getColumnType(i);
        }
        List<Object[]> rows = new ArrayList<>();
        boolean truncated = false;
        while (rs.next()) {
            if (rows.size() >= maxRows) {
                truncated = true;
                break;
            }
            Object[] row = new Object[count];
            for (int i = 0; i < count; i++) {
                row[i] = value(rs, i + 1, types[i]);
            }
            rows.add(row);
        }
        return new ResultTable(columns, rows, truncated);
    }

    private static Object value(ResultSet rs, int index, int type) throws SQLException {
        return switch (type) {
            case Types.BINARY, Types.VARBINARY, Types.LONGVARBINARY -> {
                byte[] bytes = rs.getBytes(index);
                yield bytes == null ? null : "0x" + HexFormat.of().withUpperCase().formatHex(bytes);
            }
            case Types.DATE, Types.TIMESTAMP -> {
                Timestamp ts = rs.getTimestamp(index);
                yield ts == null ? null : ts.toLocalDateTime();
            }
            case Types.TINYINT, Types.SMALLINT, Types.INTEGER, Types.BIGINT, Types.DECIMAL, Types.NUMERIC, Types.REAL,
                 Types.FLOAT, Types.DOUBLE, Types.BIT, Types.BOOLEAN -> rs.getObject(index);
            default -> rs.getString(index);
        };
    }

    private static void logMessages(SQLWarning warning) {
        for (SQLWarning w = warning; w != null; w = w.getNextWarning()) {
            log.debug("SQL message: {}", w.getMessage());
        }
    }
}
