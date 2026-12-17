package vn.mani.sqltoolkit.manifest;

import java.io.IOException;
import java.io.InputStream;
import java.util.HashSet;
import java.util.Set;

import org.springframework.core.io.ResourceLoader;
import org.springframework.stereotype.Component;

import lombok.RequiredArgsConstructor;
import tools.jackson.databind.json.JsonMapper;
import vn.mani.sqltoolkit.util.ResourceLocationUtil;

/** Đọc manifest từ classpath (mặc định) hoặc file (đường dẫn thường / file:...), kiểm id không trùng và có SQL. */
@Component
@RequiredArgsConstructor
public class ManifestLoader {

    private final ResourceLoader resourceLoader;
    private final JsonMapper jsonMapper;

    public QueryManifest load(String location) throws IOException {
        try (InputStream in = resourceLoader.getResource(ResourceLocationUtil.resolve(location)).getInputStream()) {
            QueryManifest manifest = jsonMapper.readValue(in, QueryManifest.class);
            validate(manifest);
            return manifest;
        }
    }

    private static void validate(QueryManifest manifest) {
        Set<String> ids = new HashSet<>();
        for (QueryDefinition q : manifest.queries()) {
            if (q.id() == null || q.id().isBlank() || q.sql() == null || q.sql().isBlank() || q.sheet() == null) {
                throw new IllegalArgumentException("Query trong manifest thiếu id / sheet / sql: " + q.id());
            }
            if (!ids.add(q.id())) {
                throw new IllegalArgumentException("Trùng id query trong manifest: " + q.id());
            }
        }
    }
}
