"""Integration tests for the Java runtime (our addition).

Needs Falcon running on FALCON_URL (default http://127.0.0.1:8010) and the
image cs-lms/falcon-java built. Run: .venv/bin/python -m pytest tests/test_java_runtime.py
or: .venv/bin/python tests/test_java_runtime.py
"""
import json
import os
import unittest
import urllib.request

FALCON_URL = os.getenv("FALCON_URL", "http://127.0.0.1:8010")

SHOP = """
public class Main {
    static int milkCost(int milkAmount) {
        return milkAmount * (99 + 25);
    }
    static int[] firstTwo() {
        return new int[] {1, 2};
    }
    static String greet(String name) {
        return "Hello " + name;
    }
    static double half(int n) {
        return n / 2.0;
    }
    static int boom() {
        throw new IllegalStateException("no milk");
    }
}
"""

PROGRAM = """
import java.util.Scanner;
public class Main {
    public static void main(String[] args) {
        int milkAmount = new Scanner(System.in).nextInt();
        System.out.println(milkAmount * (99 + 25));
    }
}
"""


def execute(code, files):
    """POST /exec and return the messages of the run (one JSON message per line)."""
    body = json.dumps({
        "runtime": "java",
        "code": code,
        "files": files,
        "raw_output": True,
    }).encode()
    request = urllib.request.Request(
        f"{FALCON_URL}/exec", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return [json.loads(line) for line in response.read().decode().splitlines() if line.strip()]


def stdout_of(messages):
    return "".join(m.get("data", "") for m in messages if m.get("msgtype") == "write")


def status_of(messages):
    return next(m["exitstatus"] for m in messages if m.get("msgtype") == "exitstatus")


def run(code, stdin):
    messages = execute(code, [{"filename": "stdin", "contents": stdin}])
    return stdout_of(messages), status_of(messages)


def run_junit(code, test):
    """Run the test file MainTest.java on the code file Main.java.

    Returns (tests, stdout, status). tests is the list in the "junit" message,
    or None when the run sent no such message (for example a compile error)."""
    messages = execute(code, [{"filename": "MainTest.java", "contents": test}])
    report = next((m for m in messages if m.get("msgtype") == "junit"), None)
    tests = report["tests"] if report else None
    return tests, stdout_of(messages), status_of(messages)


class TestProgramMode(unittest.TestCase):
    def test_program_reads_stdin(self):
        self.assertEqual(run(PROGRAM, "3"), ("372\n", 0))


class TestCallMode(unittest.TestCase):
    def test_call_prints_return_value(self):
        self.assertEqual(run(SHOP, "call: milkCost(3)"), ("372\n", 0))

    def test_call_without_space_after_colon(self):
        self.assertEqual(run(SHOP, "call:milkCost(1)"), ("124\n", 0))

    def test_call_prints_array_contents(self):
        self.assertEqual(run(SHOP, "call: firstTwo()"), ("[1, 2]\n", 0))

    def test_call_prints_string_as_is(self):
        self.assertEqual(run(SHOP, 'call: greet("Steven")'), ("Hello Steven\n", 0))

    def test_call_prints_double(self):
        self.assertEqual(run(SHOP, "call: half(3)"), ("1.5\n", 0))

    def test_class_without_main_method_is_fine(self):
        stdout, status = run(SHOP, "call: milkCost(0)")
        self.assertEqual((stdout, status), ("0\n", 0))

    def test_unknown_method_gives_compile_error(self):
        stdout, status = run(SHOP, "call: teaCost(3)")
        self.assertNotEqual(status, 0)
        self.assertIn("cannot find symbol", stdout)

    def test_exception_is_reported(self):
        stdout, status = run(SHOP, "call: boom()")
        self.assertNotEqual(status, 0)
        self.assertIn("IllegalStateException: no milk", stdout)


MILK = """
public class Main {
    static int milkCost(int milkAmount) {
        return milkAmount * (99 + 25);
    }
}
"""

MILK_TEST = """
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class MainTest {
    @Test
    void threeBottlesCost372() {
        assertEquals(372, Main.milkCost(3));
    }
}
"""

# The gotcha from the lesson: the Pfand (25) is added once, not for each bottle.
MILK_FAULTY = """
public class Main {
    static int milkCost(int milkAmount) {
        return milkAmount * 99 + 25;
    }
}
"""

SHARE = """
public class Main {
    static int perBottle(int total, int bottles) {
        return total / bottles;
    }
}
"""

SHARE_TEST = """
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class MainTest {
    @Test
    void noBottles() {
        assertEquals(0, Main.perBottle(10, 0));
    }
}
"""

TWO_TESTS = """
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class MainTest {
    @Test
    void noBottlesCostNothing() {
        System.out.println("checking zero");
        assertEquals(0, Main.milkCost(0));
    }

    @Test
    void oneBottleCosts124() {
        assertEquals(124, Main.milkCost(1), "one bottle with Pfand");
    }
}
"""

NO_TESTS = """
class MainTest {
    void notATest() {
    }
}
"""

ENDLESS_TEST = """
import org.junit.jupiter.api.Test;

class MainTest {
    @Test
    void neverEnds() {
        while (true) {
        }
    }
}
"""


class TestJUnitMode(unittest.TestCase):
    def test_a_green_test_is_reported_as_passed(self):
        tests, _, status = run_junit(MILK, MILK_TEST)
        self.assertEqual(tests, [{"name": "threeBottlesCost372", "status": "passed", "message": ""}])
        self.assertEqual(status, 0)

    def test_a_red_test_is_reported_as_failed_with_its_message(self):
        tests, _, status = run_junit(MILK_FAULTY, MILK_TEST)
        self.assertEqual(tests, [{
            "name": "threeBottlesCost372",
            "status": "failed",
            "message": "expected: <372> but was: <322>",
        }])
        self.assertNotEqual(status, 0)

    def test_an_exception_in_the_code_is_reported_with_its_line(self):
        tests, _, status = run_junit(SHARE, SHARE_TEST)
        self.assertEqual(tests, [{
            "name": "noBottles",
            "status": "failed",
            "message": "java.lang.ArithmeticException: / by zero at Main.perBottle(Main.java:4)",
        }])
        self.assertNotEqual(status, 0)

    def test_each_test_gets_its_own_result(self):
        tests, _, status = run_junit(MILK_FAULTY, TWO_TESTS)
        self.assertEqual(sorted(tests, key=lambda test: test["name"]), [
            {"name": "noBottlesCostNothing", "status": "failed",
             "message": "expected: <0> but was: <25>"},
            {"name": "oneBottleCosts124", "status": "passed", "message": ""},
        ])
        self.assertNotEqual(status, 0)

    def test_what_a_test_prints_is_normal_output(self):
        _, stdout, _ = run_junit(MILK, TWO_TESTS)
        self.assertEqual(stdout, "checking zero\n")

    def test_a_compile_error_gives_the_compiler_message_and_no_results(self):
        tests, stdout, status = run_junit(MILK, MILK_TEST.replace("Main.milkCost(3)", "Main.teaCost(3)"))
        self.assertIsNone(tests)
        self.assertIn("MainTest.java:8: error: cannot find symbol", stdout)
        self.assertNotEqual(status, 0)

    def test_a_file_without_tests_is_not_a_pass(self):
        tests, _, status = run_junit(MILK, NO_TESTS)
        self.assertEqual(tests, [])
        self.assertNotEqual(status, 0)

    def test_a_test_that_never_ends_is_stopped_without_results(self):
        tests, _, status = run_junit(MILK, ENDLESS_TEST)
        self.assertIsNone(tests)
        self.assertEqual(status, 124)


if __name__ == "__main__":
    unittest.main()
