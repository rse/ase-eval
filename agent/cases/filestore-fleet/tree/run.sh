#!/bin/sh
#   run target/filestore.war on a Tomcat of its own in target/tomcat, see README.md
set -eu
cd "$(dirname "$0")"
home="${TOMCAT_HOME:-/usr/share/tomcat11}"
base="$PWD/target/tomcat"
files="${FILES_DIR:-$PWD/target/files}"
rm -rf "$base"
mkdir -p "$base/conf/Catalina/localhost" "$base/webapps" "$base/logs" "$base/temp" "$base/work" "$files"
cp "$home/skel/conf/web.xml" "$base/conf/" 2>/dev/null || cp "$home/conf/web.xml" "$base/conf/"
cp target/filestore.war "$base/webapps/ROOT.war"
cat > "$base/conf/server.xml" <<END
<Server port="-1">
  <Service name="Catalina">
    <Connector port="${SERVER_PORT:-8080}" address="127.0.0.1" protocol="HTTP/1.1" />
    <Engine name="Catalina" defaultHost="localhost">
      <Host name="localhost" appBase="webapps" autoDeploy="false" />
    </Engine>
  </Service>
</Server>
END
cat > "$base/conf/Catalina/localhost/ROOT.xml" <<END
<Context>
  <Resource name="jdbc/main" auth="Container" type="javax.sql.DataSource" driverClassName="org.postgresql.Driver"
    url="$DB_URL" username="$DB_USER" password="$DB_PASSWORD" maxTotal="2" maxWaitMillis="2000" />
  <Environment name="files/dir" type="java.lang.String" value="$files" override="false" />
</Context>
END
exec java -Dcatalina.home="$home" -Dcatalina.base="$base" -Djava.io.tmpdir="$base/temp" \
    -Dcommon.loader="$PWD/target/server-libs/*.jar,$home/lib/*.jar" \
    -cp "$home/bin/bootstrap.jar:$home/bin/tomcat-juli.jar" org.apache.catalina.startup.Bootstrap start
