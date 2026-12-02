# Java runtime for Falcon (added for the CS degree LMS trial).
# The learner's code is mounted at /app/Main.java; test input at /app/stdin.
# JUnit mode: the learner's test is mounted at /app/MainTest.java (see run.sh).
FROM eclipse-temurin:21-jdk

# Learner containers have no network, so JUnit must be in the image.
# The version matches CS/Java/code/build.gradle.kts (junit-bom 5.14.5 = platform 1.14.5).
ADD --chmod=644 \
    --checksum=sha256:beab16fb1a3e7d474e5831a9d6411f31c2e6f58b3b3330e4fd6dd84a296211fb \
    https://repo1.maven.org/maven2/org/junit/platform/junit-platform-console-standalone/1.14.5/junit-platform-console-standalone-1.14.5.jar \
    /opt/junit/junit.jar
COPY FalconJUnit.java /opt/junit/src/FalconJUnit.java
RUN javac -cp /opt/junit/junit.jar -d /opt/junit/runner /opt/junit/src/FalconJUnit.java
# The run container runs as Falcon's user, not root. ADD --chmod also gave the folder /opt/junit the mode 644,
# so open the folders and files for reading.
RUN chmod -R a+rX /opt/junit

COPY run.sh /run.sh
RUN chmod +x /run.sh
WORKDIR /app
ENTRYPOINT ["/run.sh"]
