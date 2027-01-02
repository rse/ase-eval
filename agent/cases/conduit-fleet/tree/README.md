# Conduit

The backend of Conduit, a blogging platform following the RealWorld specification (Spring Boot 4.2, Java 21, H2 in memory).

    mvn verify              # builds target/conduit-1.0.0.jar, and runs the tests
    mvn spring-boot:run     # runs the service

The port is given by `SERVER_PORT` (default 8080), and the secret for the tokens by `JWT_SECRET` (at least 32 bytes).
