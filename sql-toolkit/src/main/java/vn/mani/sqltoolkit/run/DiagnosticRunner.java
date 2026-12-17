package vn.mani.sqltoolkit.run;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.SQLException;
import java.time.Duration;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.slf4j.MDC;
import org.springframework.boot.info.BuildProperties;
import org.springframework.stereotype.Service;

import ch.qos.logback.classic.spi.ILoggingEvent;
import ch.qos.logback.core.FileAppender;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import vn.mani.sqltoolkit.db.ConnectionFactory;
import vn.mani.sqltoolkit.db.FrkLoader;
import vn.mani.sqltoolkit.db.FrkProcedures;
import vn.mani.sqltoolkit.db.QueryExecutor;
import vn.mani.sqltoolkit.db.ResultTable;
import vn.mani.sqltoolkit.db.ServerInfo;
import vn.mani.sqltoolkit.db.ServerProbe;
import vn.mani.sqltoolkit.manifest.ManifestLoader;
import vn.mani.sqltoolkit.manifest.QueryDefinition;
import vn.mani.sqltoolkit.manifest.QueryManifest;
import vn.mani.sqltoolkit.manifest.QueryScope;
import vn.mani.sqltoolkit.output.QueryOutcome;
import vn.mani.sqltoolkit.output.QueryStatus;
import vn.mani.sqltoolkit.output.Uploader;
import vn.mani.sqltoolkit.output.WorkbookWriter;
import vn.mani.sqltoolkit.util.LogFileUtil;
import vn.mani.sqltoolkit.util.SqlTemplateUtil;
import vn.mani.sqltoolkit.util.ZipUtil;

/**
 * Một lần thu thập: kết nối → đọc instance → nạp FRK thành temp procedure (không cài gì lên server) → chạy từng query của manifest, lỗi query nào ghi vào Summary
 * rồi chạy tiếp → workbook + plan/deadlock + run.log → zip → upload.
 */
@Slf4j
@Service
@RequiredArgsConstructor
public class DiagnosticRunner {

    private static final Set<String> SYSTEM_DATABASES = Set.of("master", "model", "msdb", "tempdb", "rdsadmin");
    private static final DateTimeFormatter STAMP = DateTimeFormatter.ofPattern("yyyyMMdd_HHmmss");

    private final ConnectionFactory connectionFactory;
    private final ServerProbe serverProbe;
    private final QueryExecutor queryExecutor;
    private final FrkLoader frkLoader;
    private final ManifestLoader manifestLoader;
    private final Uploader uploader;
    private final BuildProperties buildProperties;

    public RunResult run(RunRequest request) throws IOException, SQLException, InterruptedException {
        QueryManifest manifest = manifestLoader.load(request.manifest());
        LocalDateTime started = LocalDateTime.now();
        String stamp = started.format(STAMP);
        String baseName = safeFileName(request.connection().server()) + "_" + stamp;
        Path runDir = request.outputDir().resolve(baseName);
        Files.createDirectories(runDir);
        MDC.put("traceId", stamp);
        FileAppender<ILoggingEvent> logFile = LogFileUtil.attach(runDir.resolve("run.log"), request.logPattern());
        List<QueryOutcome> outcomes = new ArrayList<>();
        Path workbookFile = runDir.resolve(baseName + ".xlsx");
        try (WorkbookWriter writer = new WorkbookWriter(runDir, request.maxCellChars())) {
            log.info("Kết nối {} …", request.connection().server());
            Connection connection = connectionFactory.open(request.connection());
            try {
                ServerInfo server = serverProbe.probe(connection);
                log.info("{} — SQL Server {} {} (EngineEdition {}), login {} sysadmin={}", server.serverName(),
                        server.productVersion(), server.edition(), server.engineEdition(), server.login(), server.sysadmin());
                FrkProcedures frk = frkLoader.load(connection, request.frkScripts(), request.queryTimeoutSeconds());
                List<String> databases = targetDatabases(request, server);
                List<PlannedQuery> plan = plan(manifest, request, databases);
                int n = 0;
                for (PlannedQuery planned : plan) {
                    MDC.put("spanId", planned.definition().id());
                    log.info("[{}/{}] {}{}", ++n, plan.size(), planned.definition().id(),
                            planned.database() == null ? "" : " @ " + planned.database());
                    if (!connection.isValid(5)) {
                        log.warn("Kết nối đã đóng, mở lại");
                        connection.close();
                        connection = connectionFactory.open(request.connection());
                        frk = frkLoader.load(connection, request.frkScripts(), request.queryTimeoutSeconds());
                    }
                    outcomes.add(runOne(connection, planned, server, frk, request, writer));
                    MDC.remove("spanId");
                }
                writer.writeSummary(facts(server, frk, request, databases, started, outcomes), outcomes);
            } finally {
                connection.close();
            }
            writer.save(workbookFile);
            log.info("Xong: {}", workbookFile);
        } catch (IOException | SQLException | RuntimeException e) {
            log.error("Dừng: {} (log: {})", e.getMessage(), runDir.resolve("run.log"));
            throw e;
        } finally {
            LogFileUtil.detach(logFile);
            MDC.clear();
        }
        Path zip = null;
        if (request.zip()) {
            zip = request.outputDir().resolve(baseName + ".zip");
            ZipUtil.zipDirectory(runDir, zip);
            log.info("Đã nén: {}", zip);
        }
        if (request.uploadUrl() != null) {
            Path file = zip != null ? zip : workbookFile;
            int status = uploader.upload(file, request.uploadUrl());
            log.info("Đã upload {} (HTTP {})", file.getFileName(), status);
        }
        return new RunResult(runDir, workbookFile, zip, outcomes);
    }

    private QueryOutcome runOne(Connection connection, PlannedQuery planned, ServerInfo server, FrkProcedures frk,
            RunRequest request, WorkbookWriter writer) throws IOException {
        QueryDefinition q = planned.definition();
        String skip = skipReason(q, server, frk, request);
        if (skip != null) {
            log.info("  bỏ qua: {}", skip);
            return new QueryOutcome(q.id(), planned.database(), QueryStatus.SKIPPED, 0, 0, List.of(), skip);
        }
        int timeout = (q.timeoutSeconds() == null ? request.queryTimeoutSeconds() : q.timeoutSeconds())
                + (q.sql().contains("{sampleSeconds}") ? request.sampleSeconds() : 0);
        String sql = SqlTemplateUtil.render(q.sql(), tokens(planned.database(), request));
        List<ResultTable> tables = new ArrayList<>();
        String error = null;
        long start = System.nanoTime();
        try {
            if (planned.database() != null && !server.isAzureSqlDatabase()) {
                queryExecutor.run(connection, "USE " + SqlTemplateUtil.quoteName(planned.database()), timeout);
            }
            queryExecutor.execute(connection, sql, timeout, request.maxRows(), tables);
        } catch (SQLException e) {
            error = e.getMessage();
            log.warn("  lỗi: {}", error);
        } finally {
            if (planned.database() != null && !server.isAzureSqlDatabase()) {
                try {
                    queryExecutor.run(connection, "USE [master]", 30);
                } catch (SQLException e) {
                    log.debug("USE [master] lỗi: {}", e.getMessage());
                }
            }
        }
        double seconds = (System.nanoTime() - start) / 1e9;
        List<String> sheets = new ArrayList<>();
        long rows = 0;
        String prefix = safeFileName(q.id() + (planned.database() == null ? "" : "_" + planned.database()));
        for (int i = 0; i < tables.size(); i++) {
            ResultTable table = tables.get(i);
            String sheet = planned.database() == null ? q.sheetFor(i) : shortDb(planned.database()) + " " + q.sheetFor(i);
            sheets.add(writer.writeTable(sheet, table, q.exports(), tables.size() == 1 ? prefix : prefix + "_" + (i + 1)));
            rows += table.rows().size();
        }
        QueryStatus status = error == null ? QueryStatus.OK : tables.isEmpty() ? QueryStatus.ERROR : QueryStatus.PARTIAL;
        String message = error != null ? error : tables.stream().anyMatch(ResultTable::truncated) ? "dừng ở max-rows" : null;
        log.info("  {} — {} result set, {} dòng, {} s", status, tables.size(), rows, String.format("%.1f", seconds));
        return new QueryOutcome(q.id(), planned.database(), status, rows, seconds, sheets, message);
    }

    private static String skipReason(QueryDefinition q, ServerInfo server, FrkProcedures frk, RunRequest request) {
        for (String proc : q.requires()) {
            if (!frk.has(proc)) {
                return "không tạo được #" + proc + ": " + frk.failures().getOrDefault(proc, "không có trong " + request.frkScripts());
            }
        }
        if (q.minMajorVersion() != null && !server.isAzureSqlDatabase() && server.majorVersion() < q.minMajorVersion()) {
            return "cần SQL Server bản chính ≥ " + q.minMajorVersion() + ", server là " + server.majorVersion();
        }
        if (q.excludeEngineEditions().contains(server.engineEdition())) {
            return "không hỗ trợ EngineEdition " + server.engineEdition();
        }
        if (q.requiresSysadmin() && !server.sysadmin()) {
            return "cần quyền sysadmin";
        }
        if (q.sql().contains("{sampleSeconds}") && request.sampleSeconds() <= 0) {
            return "sample-seconds = 0";
        }
        return null;
    }

    private static List<PlannedQuery> plan(QueryManifest manifest, RunRequest request, List<String> databases) {
        List<QueryDefinition> selected = manifest.queries().stream()
                .filter(q -> request.only().isEmpty() ? q.defaultEnabled() : request.only().contains(q.id()))
                .filter(q -> !request.skip().contains(q.id()))
                .toList();
        List<PlannedQuery> plan = new ArrayList<>();
        selected.stream().filter(q -> q.scope() == QueryScope.SERVER).forEach(q -> plan.add(new PlannedQuery(q, null)));
        for (String db : databases) {
            selected.stream().filter(q -> q.scope() == QueryScope.DATABASE).forEach(q -> plan.add(new PlannedQuery(q, db)));
        }
        return plan;
    }

    private static List<String> targetDatabases(RunRequest request, ServerInfo server) {
        if (request.databases() != null && !request.databases().isEmpty()) {
            List<String> missing = request.databases().stream()
                    .filter(db -> server.databases().stream().noneMatch(db::equalsIgnoreCase)).toList();
            if (!missing.isEmpty()) {
                throw new IllegalArgumentException("Không có / không truy cập được database: " + missing);
            }
            return request.databases();
        }
        if (!request.deepDive()) {
            return List.of();
        }
        return server.databases().stream().filter(db -> !SYSTEM_DATABASES.contains(db.toLowerCase())).toList();
    }

    private static Map<String, String> tokens(String database, RunRequest request) {
        Map<String, String> tokens = new LinkedHashMap<>();
        tokens.put("top", String.valueOf(request.top()));
        tokens.put("sampleSeconds", String.valueOf(request.sampleSeconds()));
        if (database != null) {
            tokens.put("databaseName", SqlTemplateUtil.quoteName(database));
            tokens.put("database", SqlTemplateUtil.unicodeLiteral(database));
        }
        return tokens;
    }

    private Map<String, Object> facts(ServerInfo server, FrkProcedures frk, RunRequest request, List<String> databases, LocalDateTime started,
            List<QueryOutcome> outcomes) {
        LocalDateTime finished = LocalDateTime.now();
        Map<String, Object> facts = new LinkedHashMap<>();
        facts.put("Server", server.serverName());
        facts.put("Connected as", server.login() + (server.sysadmin() ? " (sysadmin)" : ""));
        facts.put("Product version", server.productVersion());
        facts.put("Edition", server.edition() + " / EngineEdition " + server.engineEdition());
        facts.put("Version", server.versionText().replaceAll("\\s+", " ").trim());
        facts.put("First Responder Kit", frk.version() + " as session temp procedures (nothing installed): "
                + String.join(", ", frk.names()) + (frk.failures().isEmpty() ? "" : "; failed: " + frk.failures().keySet()));
        facts.put("Deep dive databases", databases.isEmpty() ? "(none)" : String.join(", ", databases));
        facts.put("Started", started);
        facts.put("Finished", finished);
        facts.put("Duration (s)", Duration.between(started, finished).toSeconds());
        for (QueryStatus status : QueryStatus.values()) {
            facts.put("Queries " + status, outcomes.stream().filter(o -> o.status() == status).count());
        }
        facts.put("Toolkit", "sql-toolkit " + buildProperties.getVersion() + ", manifest " + request.manifest());
        return facts;
    }

    private static String shortDb(String database) {
        return database.length() > 12 ? database.substring(0, 12) : database;
    }

    private static String safeFileName(String value) {
        return value.replaceAll("[^A-Za-z0-9._-]+", "_");
    }
}
