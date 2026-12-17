package vn.mani.sqltoolkit.db;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Arrays;
import java.util.Comparator;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.core.io.support.ResourcePatternResolver;
import org.springframework.stereotype.Component;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import vn.mani.sqltoolkit.util.FrkScriptUtil;
import vn.mani.sqltoolkit.util.ResourceLocationUtil;
import vn.mani.sqltoolkit.util.SqlBatchUtil;

/**
 * Nạp First Responder Kit thành temporary procedure ({@code #sp_Blitz…}) của phiên — không tạo object nào trên server,
 * phiên đóng là SQL Server tự xoá. Nguồn mặc định là bản FRK đóng gói trong jar; {@code --frk-scripts} trỏ sang thư mục
 * FRK khác (sp_Blitz*.sql hoặc Install-All-Scripts.sql, chỉ lấy batch định nghĩa proc, bỏ stub / proc khác).
 */
@Slf4j
@Component
@RequiredArgsConstructor
public class FrkLoader {

    private static final ResourcePatternResolver RESOLVER = new PathMatchingResourcePatternResolver();

    private final QueryExecutor queryExecutor;

    public FrkProcedures load(Connection connection, String location, int timeoutSeconds) throws IOException, SQLException {
        Map<String, String> definitions = definitions(location);
        String version = definitions.values().stream().map(FrkScriptUtil::versionDate).flatMap(Optional::stream)
                .max(String::compareTo).orElse(null);
        // bản cài chuẩn của FRK tạo proc với hai SET này; JDBC mặc định cũng vậy nhưng đặt lại cho chắc
        queryExecutor.run(connection, "SET ANSI_NULLS ON; SET QUOTED_IDENTIFIER ON;", timeoutSeconds);
        Set<String> names = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
        Map<String, String> failures = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        for (Map.Entry<String, String> definition : definitions.entrySet()) {
            try {
                queryExecutor.run(connection, FrkScriptUtil.toTempProcedure(definition.getValue(), definitions.keySet()),
                        timeoutSeconds);
                names.add(definition.getKey());
            } catch (SQLException e) {
                failures.put(definition.getKey(), e.getMessage());
                log.warn("Không tạo được #{}: {}", definition.getKey(), e.getMessage());
            }
        }
        log.info("First Responder Kit {} nạp thành temp procedure: {}", version, names);
        return new FrkProcedures(version, names, failures);
    }

    /** Tên proc → batch định nghĩa; một proc xuất hiện nhiều lần (Install-All-Scripts + file lẻ) thì lấy lần sau. */
    private static Map<String, String> definitions(String location) throws IOException {
        String pattern = ResourceLocationUtil.resolve(location);
        if (!pattern.contains("*") && !pattern.toLowerCase().endsWith(".sql")) {
            pattern = pattern.replaceAll("[\\\\/]+$", "") + "/*.sql";
        }
        Map<String, String> definitions = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        Resource[] resources = RESOLVER.getResources(pattern);
        Arrays.sort(resources, Comparator.comparing(r -> String.valueOf(r.getFilename())));
        for (Resource resource : resources) {
            String text = resource.getContentAsString(StandardCharsets.UTF_8).replace("﻿", "");
            for (String batch : SqlBatchUtil.split(text)) {
                FrkScriptUtil.procedureName(batch).ifPresent(name -> definitions.put(name, batch));
            }
        }
        if (definitions.isEmpty()) {
            throw new IOException("Không thấy định nghĩa sp_Blitz* trong " + location);
        }
        return definitions;
    }
}
