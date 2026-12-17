package vn.mani.sqltoolkit.util;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.Test;

class SqlTemplateUtilTest {

    @Test
    void rendersTokensAndEscapesNames() {
        String db = "O'Brien]DB";
        String sql = SqlTemplateUtil.render("EXEC {frk}sp_BlitzIndex @DatabaseName = {database}; USE {databaseName};",
                Map.of("frk", "[master].[dbo].", "database", SqlTemplateUtil.unicodeLiteral(db),
                        "databaseName", SqlTemplateUtil.quoteName(db)));
        assertThat(sql).isEqualTo("EXEC [master].[dbo].sp_BlitzIndex @DatabaseName = N'O''Brien]DB'; USE [O'Brien]]DB];");
    }
}
