package vn.mani.sqltoolkit.db;

import java.util.List;

/**
 * Một result set đã đọc vào bộ nhớ.
 *
 * @param truncated còn dòng nhưng đã dừng ở max-rows
 */
public record ResultTable(List<String> columns, List<Object[]> rows, boolean truncated) {
}
