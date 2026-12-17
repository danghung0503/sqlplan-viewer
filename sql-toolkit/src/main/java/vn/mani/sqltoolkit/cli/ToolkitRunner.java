package vn.mani.sqltoolkit.cli;

import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.ExitCodeGenerator;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

import lombok.RequiredArgsConstructor;
import picocli.CommandLine;
import picocli.CommandLine.Model.OptionSpec;

/** Chạy picocli trong Spring; mặc định option --x-y = property toolkit.x-y của application.yml. */
@Component
@RequiredArgsConstructor
public class ToolkitRunner implements CommandLineRunner, ExitCodeGenerator {

    private final ToolkitCommand command;
    private final Environment environment;
    private int exitCode;

    @Override
    public void run(String... args) {
        CommandLine cli = new CommandLine(command);
        cli.setDefaultValueProvider(arg -> arg instanceof OptionSpec option
                ? environment.getProperty("toolkit." + option.longestName().replaceFirst("^-+", ""))
                : null);
        cli.setExecutionExceptionHandler((ex, line, parsed) -> {
            line.getErr().println("Lỗi: " + ex.getMessage());
            return 1;
        });
        exitCode = cli.execute(args);
    }

    @Override
    public int getExitCode() {
        return exitCode;
    }
}
