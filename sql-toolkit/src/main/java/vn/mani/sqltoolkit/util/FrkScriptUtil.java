package vn.mani.sqltoolkit.util;

import java.util.Comparator;
import java.util.Optional;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

/**
 * Biến định nghĩa proc First Responder Kit thành temporary procedure của phiên ({@code #sp_Blitz…}) để không tạo object nào
 * trên server — giống Consultant Toolkit. Đổi cả các chỗ proc gọi nhau (sp_Blitz → sp_ineachdb, sp_BlitzFirst →
 * sp_BlitzWho / sp_BlitzCache, sp_BlitzCache gọi chính nó…); chuỗi gợi ý trong kết quả ("EXEC sp_BlitzCache @…") giữ nguyên.
 */
public final class FrkScriptUtil {

    /** Batch định nghĩa một proc FRK: CREATE / ALTER / CREATE OR ALTER PROCEDURE [dbo].[sp_Blitz…] (cho phép comment đầu). */
    private static final Pattern DEFINITION = Pattern.compile(
            "^(?:\\s|--[^\\n]*\\n|/\\*.*?\\*/)*(?:CREATE\\s+OR\\s+ALTER|CREATE|ALTER)\\s+PROC(?:EDURE)?\\s+"
                    + "(?:\\[?dbo\\]?\\s*\\.\\s*)?\\[?(sp_Blitz\\w*|sp_ineachdb)\\]?(?!\\w)",
            Pattern.CASE_INSENSITIVE | Pattern.DOTALL);
    private static final Pattern VERSION_DATE = Pattern.compile("@VersionDate\\s*=\\s*'(\\d{8})'", Pattern.CASE_INSENSITIVE);

    private FrkScriptUtil() {
    }

    /** Tên proc nếu batch là định nghĩa proc FRK; batch khác (SET, stub "IF OBJECT_ID … CREATE … AS RETURN 0") → rỗng. */
    public static Optional<String> procedureName(String batch) {
        Matcher m = DEFINITION.matcher(batch);
        return m.find() ? Optional.of(m.group(1)) : Optional.empty();
    }

    public static Optional<String> versionDate(String batch) {
        Matcher m = VERSION_DATE.matcher(batch);
        return m.find() ? Optional.of(m.group(1)) : Optional.empty();
    }

    /**
     * @param names mọi proc FRK nạp trong phiên: lời gọi tới chúng được đổi sang bản {@code #}
     */
    public static String toTempProcedure(String batch, Set<String> names) {
        Matcher m = DEFINITION.matcher(batch);
        if (!m.find()) {
            throw new IllegalArgumentException("Batch không phải định nghĩa proc First Responder Kit");
        }
        String sql = "CREATE PROCEDURE #" + m.group(1) + batch.substring(m.end());
        String alt = names.stream().sorted(Comparator.comparingInt(String::length).reversed()).map(Pattern::quote)
                .collect(Collectors.joining("|", "(", ")"));
        // EXEC đứng đầu dòng: lời gọi thật, kể cả trong SQL động
        sql = Pattern.compile("^(\\s*EXEC(?:UTE)?\\s+)(?:\\[?dbo\\]?\\.)?\\[?" + alt + "\\]?(?!\\w)",
                Pattern.CASE_INSENSITIVE | Pattern.MULTILINE).matcher(sql).replaceAll("$1#$2");
        // biến giữ lệnh gọi rồi EXEC (@var): @BlitzWho NVARCHAR(MAX) = N'EXEC dbo.sp_BlitzWho …
        sql = Pattern.compile("(@\\w+\\s+NVARCHAR\\s*\\(\\s*MAX\\s*\\)\\s*=\\s*N'EXEC(?:UTE)?\\s+)(?:\\[?dbo\\]?\\.)?" + alt + "(?!\\w)",
                Pattern.CASE_INSENSITIVE).matcher(sql).replaceAll("$1#$2");
        // kiểm tra proc đã cài: OBJECT_ID('master.dbo.sp_BlitzWho') → OBJECT_ID('tempdb..#sp_BlitzWho')
        sql = Pattern.compile("OBJECT_ID\\(\\s*N?'(?:(?:\\[?master\\]?\\.)?\\[?dbo\\]?\\.)?" + alt + "'\\s*\\)",
                Pattern.CASE_INSENSITIVE).matcher(sql).replaceAll("OBJECT_ID('tempdb..#$1')");
        return sql;
    }
}
