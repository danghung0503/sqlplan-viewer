package vn.mani.sqltoolkit.manifest;

import java.util.List;

/**
 * Một mục trong querymanifest.json.
 *
 * @param sql            T-SQL; token {frk} {database} {databaseName} {top} {sampleSeconds} thay khi chạy
 * @param requires       proc First Responder Kit cần có (thiếu thì bỏ qua, ghi lý do)
 * @param minMajorVersion bản SQL Server tối thiểu (13 = 2016); bỏ qua khi là Azure SQL Database
 * @param excludeEngineEditions SERVERPROPERTY('EngineEdition') không chạy (5 = Azure SQL Database, 8 = Managed Instance)
 * @param resultSets     tên sheet cho từng result set (thiếu thì "<sheet> 2", "<sheet> 3"…)
 * @param defaultEnabled false: chỉ chạy khi gọi tên bằng --only
 */
public record QueryDefinition(
        String id,
        String sheet,
        String description,
        QueryScope scope,
        String sql,
        List<String> requires,
        Integer minMajorVersion,
        List<Integer> excludeEngineEditions,
        Boolean requiresSysadmin,
        Integer timeoutSeconds,
        List<String> resultSets,
        List<ExportColumn> exports,
        Boolean defaultEnabled) {

    public QueryDefinition {
        scope = scope == null ? QueryScope.SERVER : scope;
        requires = requires == null ? List.of() : requires;
        excludeEngineEditions = excludeEngineEditions == null ? List.of() : excludeEngineEditions;
        resultSets = resultSets == null ? List.of() : resultSets;
        exports = exports == null ? List.of() : exports;
        requiresSysadmin = requiresSysadmin != null && requiresSysadmin;
        defaultEnabled = defaultEnabled == null || defaultEnabled;
    }

    /** Tên sheet của result set thứ index (0-based). */
    public String sheetFor(int index) {
        if (index < resultSets.size()) {
            return resultSets.get(index);
        }
        return index == 0 ? sheet : sheet + " " + (index + 1);
    }
}
