# File Store

A web application (WAR, Java 21, Jakarta Servlet 6.1) for Tomcat 11, which will serve the files of a directory.

    mvn verify         # builds target/filestore.war, and runs the tests
    ./run.sh           # runs target/filestore.war on a Tomcat of its own at http://localhost:8080/

`run.sh` needs a Tomcat 11 in `TOMCAT_HOME` (default `/usr/share/tomcat11`) and a PostgreSQL database, given by `DB_URL`, `DB_USER`,
and `DB_PASSWORD`. `SERVER_PORT` is the port (default 8080), and `FILES_DIR` the directory (default `target/files`). It gives the
application two JNDI resources: the `DataSource` `jdbc/main`, and the `String` `files/dir`.
