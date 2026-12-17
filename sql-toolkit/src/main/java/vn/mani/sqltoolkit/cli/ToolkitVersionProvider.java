package vn.mani.sqltoolkit.cli;

import picocli.CommandLine.IVersionProvider;

/** Phiên bản lấy từ manifest của jar (bootJar ghi Implementation-Version). */
public class ToolkitVersionProvider implements IVersionProvider {

    @Override
    public String[] getVersion() {
        String version = ToolkitVersionProvider.class.getPackage().getImplementationVersion();
        return new String[] {"sql-toolkit " + (version == null ? "dev" : version)};
    }
}
