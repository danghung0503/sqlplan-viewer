package vn.mani.sqltoolkit.manifest;

import java.util.List;

public record QueryManifest(String version, List<QueryDefinition> queries) {
}
