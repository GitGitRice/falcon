#!/bin/sh
# Java runtime for Falcon (CS degree LMS trial).
# The learner's code is /app/Main.java (class Main); test input is /app/stdin.
# 1. Compile. Show the compiler messages only when compiling fails, so that
#    warnings do not end up in the output that the LMS compares.
# 2. Run with a small heap (Falcon gives each container 100 MB) and stop the
#    program after 10 seconds (timeout exit code 124).
STDIN_FILE=/app/stdin
[ -f "$STDIN_FILE" ] || STDIN_FILE=/dev/null
mkdir -p /tmp/classes
if ! javac -J-Xmx64m -J-XX:+UseSerialGC -J-XX:TieredStopAtLevel=1 \
     -d /tmp/classes /app/Main.java > /tmp/javac.log 2>&1; then
  cat /tmp/javac.log
  exit 1
fi
exec timeout 10 java -Xmx64m -Xss1m -XX:+UseSerialGC -XX:TieredStopAtLevel=1 \
  -cp /tmp/classes Main < "$STDIN_FILE"
