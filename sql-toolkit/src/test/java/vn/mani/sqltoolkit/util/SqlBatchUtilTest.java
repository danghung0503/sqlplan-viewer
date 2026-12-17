package vn.mani.sqltoolkit.util;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class SqlBatchUtilTest {

    @Test
    void splitsOnGoLinesOnly() {
        String script = "CREATE PROC a AS SELECT 'GO'\nGO\n  go  -- next\nSELECT 1\r\nGO\n\nGOTO x\n";
        assertThat(SqlBatchUtil.split(script))
                .containsExactly("CREATE PROC a AS SELECT 'GO'\n", "SELECT 1\n", "\nGOTO x\n\n");
    }
}
