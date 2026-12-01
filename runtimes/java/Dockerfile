# Java runtime for Falcon (added for the CS degree LMS trial).
# The learner's code is mounted at /app/Main.java; test input at /app/stdin.
FROM eclipse-temurin:21-jdk
COPY run.sh /run.sh
RUN chmod +x /run.sh
WORKDIR /app
ENTRYPOINT ["/run.sh"]
