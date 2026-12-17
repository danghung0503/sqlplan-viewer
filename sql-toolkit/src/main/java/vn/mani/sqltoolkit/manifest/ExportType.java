package vn.mani.sqltoolkit.manifest;

/** Loại file tách ra từ một cột XML: execution plan (.sqlplan, mở bằng SSMS / sqlplan-viewer) hay deadlock graph (.xdl). */
public enum ExportType {
    PLAN("plans", ".sqlplan"),
    DEADLOCK("deadlocks", ".xdl");

    private final String folder;
    private final String extension;

    ExportType(String folder, String extension) {
        this.folder = folder;
        this.extension = extension;
    }

    public String folder() {
        return folder;
    }

    public String extension() {
        return extension;
    }
}
