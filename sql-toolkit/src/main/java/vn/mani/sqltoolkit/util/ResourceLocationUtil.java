package vn.mani.sqltoolkit.util;

/** Chuẩn hoá vị trí tài nguyên người dùng nhập: đường dẫn thường (kể cả C:\...) → file:..., còn classpath:/file:/http: giữ nguyên. */
public final class ResourceLocationUtil {

    private ResourceLocationUtil() {
    }

    public static String resolve(String location) {
        boolean springUrl = location.contains(":") && !location.matches("^[A-Za-z]:[\\\\/].*");
        return springUrl ? location : "file:" + location;
    }
}
