package vn.mani.sqltoolkit.manifest;

/** SERVER: chạy một lần cho cả instance. DATABASE: chạy trong từng database của deep dive (USE [db] trước). */
public enum QueryScope {
    SERVER, DATABASE
}
