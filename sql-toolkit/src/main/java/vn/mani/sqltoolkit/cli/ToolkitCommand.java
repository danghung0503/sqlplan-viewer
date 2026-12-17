package vn.mani.sqltoolkit.cli;

import java.io.Console;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import lombok.RequiredArgsConstructor;
import picocli.CommandLine.Command;
import picocli.CommandLine.Option;
import vn.mani.sqltoolkit.db.ConnectionOptions;
import vn.mani.sqltoolkit.manifest.ManifestLoader;
import vn.mani.sqltoolkit.manifest.QueryDefinition;
import vn.mani.sqltoolkit.output.QueryStatus;
import vn.mani.sqltoolkit.run.DiagnosticRunner;
import vn.mani.sqltoolkit.run.RunRequest;
import vn.mani.sqltoolkit.run.RunResult;

/** Dòng lệnh của toolkit. Mặc định của option lấy từ application.yml (toolkit.&lt;tên-option&gt;), xem {@link ToolkitRunner}. */
@Component
@RequiredArgsConstructor
@Command(name = "sql-toolkit", mixinStandardHelpOptions = true, versionProvider = ToolkitVersionProvider.class,
        sortOptions = false, usageHelpWidth = 120,
        description = "Thu thập chẩn đoán SQL Server (First Responder Kit + DMV) vào một file Excel, plan, deadlock, zip.",
        footer = {"", "Ví dụ:",
                "  java -jar sql-toolkit.jar -S sql01 -U dba --password-env SQL_PASSWORD",
                "  java -jar sql-toolkit.jar -S sql01,1433 -U dba -d Sales,HR          (deep dive 2 database)",
                "  java -jar sql-toolkit.jar -S sql01 --integrated --deep-dive --upload-url \"https://…presigned…\"",
                "  java -jar sql-toolkit.jar --list-queries"})
public class ToolkitCommand implements Callable<Integer> {

    private final DiagnosticRunner diagnosticRunner;
    private final ManifestLoader manifestLoader;

    @Value("${logging.pattern.file}")
    private String logPattern;

    @Option(names = {"-S", "--server"}, description = "Server: host, host,port hoặc host\\instance")
    String server;

    @Option(names = {"-U", "--user"}, description = "Login SQL Server authentication")
    String user;

    @Option(names = {"-P", "--password"}, description = "Mật khẩu (nên dùng --password-env hoặc để toolkit hỏi)")
    String password;

    @Option(names = "--password-env", description = "Tên biến môi trường chứa mật khẩu")
    String passwordEnv;

    @Option(names = {"-E", "--integrated"}, description = "Windows authentication (Windows) / Kerberos (macOS, Linux)")
    boolean integrated;

    @Option(names = "--authentication", description = "Kiểu xác thực mssql-jdbc, vd ActiveDirectoryPassword, ActiveDirectoryDefault")
    String authentication;

    @Option(names = "--encrypt", negatable = true, defaultValue = "true", fallbackValue = "true",
            description = "Mã hoá kết nối (mặc định bật; --no-encrypt để tắt)")
    boolean encrypt;

    @Option(names = {"-C", "--trust-server-certificate"}, description = "Tin chứng chỉ server không kiểm chuỗi CA")
    boolean trustServerCertificate;

    @Option(names = "--application-intent", description = "ReadOnly để chạy trên secondary đọc được của AG")
    String applicationIntent;

    @Option(names = "--multi-subnet-failover", description = "Bật MultiSubnetFailover (listener AG nhiều subnet)")
    boolean multiSubnetFailover;

    @Option(names = "--jdbc-property", description = "Thuộc tính JDBC thêm, dạng key=value (lặp được)")
    Map<String, String> jdbcProperties = new LinkedHashMap<>();

    @Option(names = {"-d", "--database"}, split = ",", description = "Deep dive vào các database này (phân tách bằng dấu phẩy)")
    List<String> databases;

    @Option(names = "--deep-dive", description = "Deep dive mọi database người dùng (khi không có --database)")
    boolean deepDive;

    @Option(names = "--only", split = ",", description = "Chỉ chạy các query id này (xem --list-queries)")
    List<String> only = List.of();

    @Option(names = "--skip", split = ",", description = "Bỏ các query id này")
    List<String> skip = List.of();

    @Option(names = {"-o", "--output-dir"}, description = "Thư mục kết quả (mặc định ${DEFAULT-VALUE})")
    Path outputDir;

    @Option(names = "--no-zip", description = "Không nén thư mục kết quả")
    boolean noZip;

    @Option(names = "--upload-url", description = "Gửi file zip bằng HTTP PUT tới URL ký sẵn (S3/MinIO presigned)")
    String uploadUrl;

    @Option(names = "--manifest", description = "File querymanifest.json riêng (mặc định ${DEFAULT-VALUE})")
    String manifest;

    @Option(names = "--frk-scripts", description = "First Responder Kit nạp thành temp procedure #sp_Blitz… (không cài gì lên server): "
            + "thư mục FRK khác (sp_Blitz*.sql / Install-All-Scripts.sql) thay bản đóng gói (mặc định ${DEFAULT-VALUE})")
    String frkScripts;

    @Option(names = "--query-timeout", description = "Timeout mỗi query, giây (mặc định ${DEFAULT-VALUE})")
    int queryTimeout;

    @Option(names = "--connect-timeout", description = "Timeout đăng nhập, giây (mặc định ${DEFAULT-VALUE})")
    int connectTimeout;

    @Option(names = "--sample-seconds", description = "Số giây sp_BlitzFirst lấy mẫu tải hiện tại, 0 = bỏ (mặc định ${DEFAULT-VALUE})")
    int sampleSeconds;

    @Option(names = "--top", description = "Số query mỗi kiểu sắp xếp của sp_BlitzCache (mặc định ${DEFAULT-VALUE})")
    int top;

    @Option(names = "--max-rows", description = "Số dòng tối đa mỗi sheet (mặc định ${DEFAULT-VALUE})")
    int maxRows;

    @Option(names = "--max-cell-chars", description = "Cắt ô dài hơn số ký tự này (mặc định ${DEFAULT-VALUE})")
    int maxCellChars;

    @Option(names = "--list-queries", description = "In danh sách query trong manifest rồi thoát")
    boolean listQueries;

    @Override
    public Integer call() throws Exception {
        if (listQueries) {
            for (QueryDefinition q : manifestLoader.load(manifest).queries()) {
                System.out.printf("%-28s %-8s %-7s %s%s%n", q.id(), q.scope(), q.defaultEnabled() ? "" : "(--only)",
                        q.description() == null ? q.sheet() : q.description(),
                        q.requires().isEmpty() ? "" : "  [" + String.join(", ", q.requires()) + "]");
            }
            return 0;
        }
        if (server == null) {
            System.err.println("Thiếu --server (xem --help)");
            return 2;
        }
        RunResult result = diagnosticRunner.run(RunRequest.builder()
                .connection(ConnectionOptions.builder()
                        .server(server)
                        .user(user)
                        .password(resolvePassword())
                        .integrated(integrated)
                        .authentication(authentication)
                        .encrypt(encrypt)
                        .trustServerCertificate(trustServerCertificate)
                        .applicationIntent(applicationIntent)
                        .multiSubnetFailover(multiSubnetFailover)
                        .connectTimeoutSeconds(connectTimeout)
                        .extraProperties(jdbcProperties)
                        .build())
                .databases(databases)
                .deepDive(deepDive)
                .only(new LinkedHashSet<>(only))
                .skip(new LinkedHashSet<>(skip))
                .outputDir(outputDir)
                .manifest(manifest)
                .frkScripts(frkScripts)
                .queryTimeoutSeconds(queryTimeout)
                .sampleSeconds(sampleSeconds)
                .top(top)
                .maxRows(maxRows)
                .maxCellChars(maxCellChars)
                .zip(!noZip)
                .uploadUrl(uploadUrl)
                .logPattern(logPattern)
                .build());
        System.out.println();
        for (QueryStatus status : QueryStatus.values()) {
            System.out.printf("%-8s %d%n", status, result.outcomes().stream().filter(o -> o.status() == status).count());
        }
        System.out.println("Workbook: " + result.workbook().toAbsolutePath());
        if (result.zip() != null) {
            System.out.println("Zip:      " + result.zip().toAbsolutePath());
        }
        return 0;
    }

    private String resolvePassword() {
        if (password != null) {
            return password;
        }
        if (passwordEnv != null) {
            String value = System.getenv(passwordEnv);
            if (value == null) {
                throw new IllegalArgumentException("Biến môi trường " + passwordEnv + " không có");
            }
            return value;
        }
        if (user == null || integrated || authentication != null) {
            return null;
        }
        Console console = System.console();
        if (console == null) {
            throw new IllegalArgumentException("Không có console để hỏi mật khẩu: dùng --password-env");
        }
        return new String(console.readPassword("Mật khẩu cho %s: ", user));
    }
}
