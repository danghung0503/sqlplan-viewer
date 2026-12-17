package vn.mani.sqltoolkit.db;

import java.util.Map;
import java.util.Set;

/**
 * First Responder Kit đã nạp thành temporary procedure trong phiên hiện tại.
 *
 * @param version  @VersionDate của sp_Blitz (vd 20261114), null nếu không đọc được
 * @param names    proc tạo được (không có dấu #)
 * @param failures proc không tạo được → thông báo lỗi
 */
public record FrkProcedures(String version, Set<String> names, Map<String, String> failures) {

    public boolean has(String name) {
        return names.stream().anyMatch(n -> n.equalsIgnoreCase(name));
    }
}
