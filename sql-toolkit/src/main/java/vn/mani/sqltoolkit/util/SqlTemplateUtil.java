package vn.mani.sqltoolkit.util;

import java.util.Map;

/** Thay token {name} trong SQL của manifest và tạo literal / định danh T-SQL an toàn. */
public final class SqlTemplateUtil {

    private SqlTemplateUtil() {
    }

    public static String render(String sql, Map<String, String> tokens) {
        String result = sql;
        for (Map.Entry<String, String> e : tokens.entrySet()) {
            result = result.replace("{" + e.getKey() + "}", e.getValue());
        }
        return result;
    }

    /** N'...' với dấu nháy đơn nhân đôi. */
    public static String unicodeLiteral(String value) {
        return value == null ? "NULL" : "N'" + value.replace("'", "''") + "'";
    }

    /** [ten] với ] nhân đôi, như QUOTENAME. */
    public static String quoteName(String name) {
        return "[" + name.replace("]", "]]") + "]";
    }
}
