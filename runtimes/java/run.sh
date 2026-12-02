#!/bin/sh
# Java runtime for Falcon (CS degree LMS trial).
# The learner's code is /app/Main.java (class Main); the test input is /app/stdin.
#
# JUnit mode: the file /app/MainTest.java exists (the learner's JUnit test).
# The runtime compiles Main.java and MainTest.java and runs all tests in them with
# FalconJUnit (see FalconJUnit.java for the result message). The test input is not
# used. A compile error prints the compiler messages and sends no result message.
#
# Without a test file there are two modes, chosen by the test input:
# - Program mode (default): run Main.main; the input is given on System.in.
# - Call mode: the input starts with "call:", then a Java expression, for example
#   "call: milkCost(3)". The runtime calls it and prints only the result, so the
#   test checks the value, not how the learner prints it. Main needs no main
#   method. The expression can use Main's static methods without "Main.",
#   because the generated class extends Main (private methods are not reachable).
#
# Compiler messages are shown only when compiling fails, so that warnings do not
# end up in the output that the LMS compares. The program gets a small heap
# (Falcon gives each container 100 MB) and is stopped after 10 seconds
# (timeout exit code 124; `-k 2`: a kill 2 s after the stop signal, for a program that ignores it).
STDIN_FILE=/app/stdin
[ -f "$STDIN_FILE" ] || STDIN_FILE=/dev/null
JAVA_OPTS="-Xmx64m -Xss1m -XX:+UseSerialGC -XX:TieredStopAtLevel=1"
CLASSES=/tmp/classes
mkdir -p "$CLASSES"

TEST_FILE=/app/MainTest.java
JUNIT_JAR=/opt/junit/junit.jar
if [ -f "$TEST_FILE" ]; then
  if ! javac -J-Xmx64m -J-XX:+UseSerialGC -J-XX:TieredStopAtLevel=1 \
       -cp "$JUNIT_JAR" -d "$CLASSES" /app/Main.java "$TEST_FILE" > /tmp/javac.log 2>&1; then
    cat /tmp/javac.log
    exit 1
  fi
  # shellcheck disable=SC2086 # JAVA_OPTS is a list of options
  exec timeout -k 2 10 java $JAVA_OPTS -cp "$JUNIT_JAR:/opt/junit/runner:$CLASSES" \
       FalconJUnit "$CLASSES"
fi

if head -c 5 "$STDIN_FILE" | grep -q '^call:'; then
  EXPRESSION=$(sed '1s/^call://' "$STDIN_FILE")
  HARNESS=/tmp/harness/FalconCall.java
  mkdir -p /tmp/harness
  {
    printf '%s\n' 'public class FalconCall extends Main {'
    printf '%s\n' '    private static String show(Object value) {'
    printf '%s\n' '        if (value == null) return "null";'
    printf '%s\n' '        if (value.getClass().isArray()) {'
    printf '%s\n' '            String text = java.util.Arrays.deepToString(new Object[] {value});'
    printf '%s\n' '            return text.substring(1, text.length() - 1);'
    printf '%s\n' '        }'
    printf '%s\n' '        return String.valueOf(value);'
    printf '%s\n' '    }'
    printf '%s\n' '    public static void main(String[] args) throws Throwable {'
    printf '%s\n' '        Object result = ('
    printf '%s\n' "$EXPRESSION"
    printf '%s\n' '        );'
    printf '%s\n' '        System.out.println(show(result));'
    printf '%s\n' '    }'
    printf '%s\n' '}'
  } > "$HARNESS"
  SOURCES="/app/Main.java $HARNESS"
  MAIN_CLASS=FalconCall
  STDIN_FILE=/dev/null
else
  SOURCES=/app/Main.java
  MAIN_CLASS=Main
fi

# shellcheck disable=SC2086 # SOURCES is a list of paths without spaces
if ! javac -J-Xmx64m -J-XX:+UseSerialGC -J-XX:TieredStopAtLevel=1 \
     -d "$CLASSES" $SOURCES > /tmp/javac.log 2>&1; then
  cat /tmp/javac.log
  exit 1
fi
exec timeout -k 2 10 java $JAVA_OPTS -cp "$CLASSES" "$MAIN_CLASS" < "$STDIN_FILE"
