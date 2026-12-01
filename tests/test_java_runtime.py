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


def run(code, stdin):
    body = json.dumps({
        "runtime": "java",
        "code": code,
        "files": [{"filename": "stdin", "contents": stdin}],
        "raw_output": True,
    }).encode()
    request = urllib.request.Request(
        f"{FALCON_URL}/exec", data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=60) as response:
        lines = [json.loads(line) for line in response.read().decode().splitlines() if line.strip()]
    stdout = "".join(m.get("data", "") for m in lines if m.get("msgtype") == "write")
    status = next(m["exitstatus"] for m in lines if m.get("msgtype") == "exitstatus")
    return stdout, status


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


if __name__ == "__main__":
    unittest.main()
