package vn.mani.sqltoolkit.util;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.regex.Pattern;

import org.junit.jupiter.api.Test;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;

class FrkScriptUtilTest {

    private static final Pattern PERMANENT_CALL = Pattern.compile(
            "^\\s*EXEC(?:UTE)?\\s+(?:dbo\\.)?\\[?(?:sp_Blitz\\w*|sp_ineachdb)", Pattern.CASE_INSENSITIVE | Pattern.MULTILINE);

    @Test
    void bundledKitBecomesTempProceduresWithoutPermanentReferences() throws IOException {
        Map<String, String> definitions = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
        for (Resource r : new PathMatchingResourcePatternResolver().getResources("classpath:frk/*.sql")) {
            String text = r.getContentAsString(StandardCharsets.UTF_8);
            definitions.put(FrkScriptUtil.procedureName(text).orElseThrow(), text);
        }
        assertThat(definitions.keySet()).contains("sp_Blitz", "sp_BlitzFirst", "sp_BlitzCache", "sp_BlitzIndex", "sp_BlitzLock",
                "sp_BlitzWho", "sp_BlitzBackups", "sp_ineachdb");
        assertThat(FrkScriptUtil.versionDate(definitions.get("sp_Blitz"))).contains("20261114");
        definitions.forEach((name, text) -> {
            String temp = FrkScriptUtil.toTempProcedure(text, definitions.keySet());
            assertThat(temp).startsWith("CREATE PROCEDURE #" + name);
            assertThat(PERMANENT_CALL.matcher(temp).find()).as(name).isFalse();
            assertThat(temp).doesNotContainIgnoringCase("OBJECT_ID('master.dbo.sp_Blitz");
        });
        String first = FrkScriptUtil.toTempProcedure(definitions.get("sp_BlitzFirst"), definitions.keySet());
        assertThat(first).contains("N'EXEC #sp_BlitzWho ", "OBJECT_ID('tempdb..#sp_BlitzWho')");
        // gợi ý trong kết quả giữ tên thật để người đọc tự chạy
        assertThat(FrkScriptUtil.toTempProcedure(definitions.get("sp_BlitzCache"), definitions.keySet()))
                .contains("'EXEC sp_BlitzCache @OnlySqlHandles = ");
    }

    @Test
    void officialInstallScriptSkipsStubAndRewritesAlter() {
        String stub = "IF OBJECT_ID('dbo.sp_BlitzWho') IS NULL\n  EXEC ('CREATE PROCEDURE dbo.sp_BlitzWho AS RETURN 0;');";
        String alter = "/* header */\nALTER PROCEDURE [dbo].[sp_BlitzWho] @Help TINYINT = 0 AS\nEXEC dbo.sp_BlitzCache @Top = 1;";
        assertThat(FrkScriptUtil.procedureName(stub)).isEmpty();
        assertThat(FrkScriptUtil.procedureName("SET ANSI_NULLS ON;")).isEmpty();
        assertThat(FrkScriptUtil.procedureName(alter)).contains("sp_BlitzWho");
        assertThat(FrkScriptUtil.toTempProcedure(alter, Set.of("sp_BlitzWho", "sp_BlitzCache")))
                .isEqualTo("CREATE PROCEDURE #sp_BlitzWho @Help TINYINT = 0 AS\nEXEC #sp_BlitzCache @Top = 1;");
    }
}
