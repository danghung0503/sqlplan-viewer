package vn.mani.sqltoolkit.util;

import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

/** Tách script kiểu SSMS / sqlcmd thành batch theo dòng chỉ có "GO" (không phân biệt hoa thường). */
public final class SqlBatchUtil {

    private static final Pattern GO = Pattern.compile("^\\s*GO\\s*(--.*)?$", Pattern.CASE_INSENSITIVE);

    private SqlBatchUtil() {
    }

    public static List<String> split(String script) {
        List<String> batches = new ArrayList<>();
        StringBuilder current = new StringBuilder();
        for (String line : script.split("\\R", -1)) {
            if (GO.matcher(line).matches()) {
                add(batches, current);
                current.setLength(0);
            } else {
                current.append(line).append('\n');
            }
        }
        add(batches, current);
        return batches;
    }

    private static void add(List<String> batches, StringBuilder batch) {
        if (!batch.toString().isBlank()) {
            batches.add(batch.toString());
        }
    }
}
