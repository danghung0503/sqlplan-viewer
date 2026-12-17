package vn.mani.sqltoolkit.manifest;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.core.io.DefaultResourceLoader;

import tools.jackson.databind.json.JsonMapper;

class ManifestLoaderTest {

    private final ManifestLoader loader = new ManifestLoader(new DefaultResourceLoader(), JsonMapper.builder().build());

    @Test
    void bundledManifestIsValid() throws Exception {
        QueryManifest manifest = loader.load("classpath:querymanifest.json");
        assertThat(manifest.queries()).hasSizeGreaterThan(40);
        assertThat(manifest.queries()).allSatisfy(q -> {
            assertThat(q.sheet().length()).as(q.id()).isLessThanOrEqualTo(q.scope() == QueryScope.DATABASE ? 18 : 31);
            q.resultSets().forEach(rs -> assertThat(rs.length()).as(q.id()).isLessThanOrEqualTo(31));
        });
        QueryDefinition lock = manifest.queries().stream().filter(q -> q.id().equals("blitz_lock")).findFirst().orElseThrow();
        assertThat(lock.exports()).extracting(ExportColumn::type).contains(ExportType.DEADLOCK);
        assertThat(lock.sheetFor(5)).isEqualTo("Deadlocks 6");
    }
}
