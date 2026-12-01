import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import org.junit.platform.engine.TestExecutionResult;
import org.junit.platform.engine.discovery.DiscoverySelectors;
import org.junit.platform.launcher.Launcher;
import org.junit.platform.launcher.LauncherDiscoveryRequest;
import org.junit.platform.launcher.TestExecutionListener;
import org.junit.platform.launcher.TestIdentifier;
import org.junit.platform.launcher.core.LauncherDiscoveryRequestBuilder;
import org.junit.platform.launcher.core.LauncherFactory;

/**
 * JUnit mode of the Java runtime (CS degree LMS trial). run.sh starts it.
 *
 * It runs every JUnit test in the classes directory given as the first argument.
 * Then it prints one Falcon message line:
 *
 *   --MSG-- {"msgtype": "junit", "tests": [{"name": ..., "status": "passed" or "failed", "message": ...}]}
 *
 * Falcon sends a line that starts with --MSG-- to the caller as a message of its own,
 * not as program output. The exit code is 0 only when at least one test ran and all
 * tests passed.
 */
public class FalconJUnit {

    private record TestResult(String name, boolean passed, String message) {}

    private static class Collector implements TestExecutionListener {
        final List<TestResult> results = new ArrayList<>();

        @Override
        public void executionFinished(TestIdentifier test, TestExecutionResult result) {
            if (!test.isTest()) {
                return;
            }
            boolean passed = result.getStatus() == TestExecutionResult.Status.SUCCESSFUL;
            String message = result.getThrowable().map(FalconJUnit::messageOf).orElse("");
            results.add(new TestResult(nameOf(test), passed, message));
        }
    }

    public static void main(String[] args) {
        Path classes = Path.of(args[0]);
        LauncherDiscoveryRequest request = LauncherDiscoveryRequestBuilder.request()
                .selectors(DiscoverySelectors.selectClasspathRoots(Set.of(classes)))
                .build();
        Launcher launcher = LauncherFactory.create();
        Collector collector = new Collector();
        launcher.execute(request, collector);

        System.out.flush();
        System.out.println("--MSG-- " + toJson(collector.results));
        boolean allPassed = collector.results.stream().allMatch(TestResult::passed);
        System.exit(!collector.results.isEmpty() && allPassed ? 0 : 1);
    }

    /** A test method "threeBottlesCost372()" is shown as "threeBottlesCost372". */
    private static String nameOf(TestIdentifier test) {
        String name = test.getDisplayName();
        return name.endsWith("()") ? name.substring(0, name.length() - 2) : name;
    }

    /**
     * A failed assertion gives its own message ("expected: <372> but was: <322>").
     * Any other exception gives its name, its message and the line in the learner's
     * files where it happened.
     */
    private static String messageOf(Throwable failure) {
        if (failure instanceof AssertionError) {
            String message = failure.getMessage();
            return message == null ? "" : message;
        }
        for (StackTraceElement frame : failure.getStackTrace()) {
            // The learner's classes have no package; JUnit and the JDK have one.
            if (!frame.getClassName().contains(".")) {
                return failure + " at " + frame;
            }
        }
        return failure.toString();
    }

    private static String toJson(List<TestResult> results) {
        StringBuilder json = new StringBuilder("{\"msgtype\": \"junit\", \"tests\": [");
        for (int i = 0; i < results.size(); i++) {
            TestResult result = results.get(i);
            if (i > 0) {
                json.append(", ");
            }
            json.append("{\"name\": ").append(quote(result.name()))
                    .append(", \"status\": ").append(quote(result.passed() ? "passed" : "failed"))
                    .append(", \"message\": ").append(quote(result.message()))
                    .append("}");
        }
        return json.append("]}").toString();
    }

    private static String quote(String text) {
        StringBuilder quoted = new StringBuilder("\"");
        for (char c : text.toCharArray()) {
            if (c == '"' || c == '\\') {
                quoted.append('\\').append(c);
            } else if (c < 0x20 || c > 0x7e) {
                quoted.append(String.format("\\u%04x", (int) c));
            } else {
                quoted.append(c);
            }
        }
        return quoted.append('"').toString();
    }
}
