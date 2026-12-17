package vn.mani.sqltoolkit.manifest;

/** Cột (so tên không phân biệt hoa thường) mà mỗi giá trị được ghi ra file riêng, ô Excel thành link tới file. */
public record ExportColumn(String column, ExportType type) {
}
