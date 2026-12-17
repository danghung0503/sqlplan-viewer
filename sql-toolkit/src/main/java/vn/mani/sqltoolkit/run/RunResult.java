package vn.mani.sqltoolkit.run;

import java.nio.file.Path;
import java.util.List;

import vn.mani.sqltoolkit.output.QueryOutcome;

/** @param zip null khi chạy --no-zip */
public record RunResult(Path runDir, Path workbook, Path zip, List<QueryOutcome> outcomes) {
}
