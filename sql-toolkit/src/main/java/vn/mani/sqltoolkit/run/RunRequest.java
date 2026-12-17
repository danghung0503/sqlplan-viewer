package vn.mani.sqltoolkit.run;

import java.nio.file.Path;
import java.util.List;
import java.util.Set;

import lombok.Builder;
import vn.mani.sqltoolkit.db.ConnectionOptions;

/**
 * Một lần thu thập.
 *
 * @param databases     deep dive vào các database này; null + deepDive = mọi database người dùng
 * @param only          chỉ chạy các query id này (kể cả query defaultEnabled=false)
 * @param frkScripts    nguồn First Responder Kit nạp thành temp procedure: classpath:frk/*.sql (bản đóng gói) hoặc thư mục
 */
@Builder
public record RunRequest(
        ConnectionOptions connection,
        List<String> databases,
        boolean deepDive,
        Set<String> only,
        Set<String> skip,
        Path outputDir,
        String manifest,
        String frkScripts,
        int queryTimeoutSeconds,
        int sampleSeconds,
        int top,
        int maxRows,
        int maxCellChars,
        boolean zip,
        String uploadUrl,
        String logPattern) {
}
