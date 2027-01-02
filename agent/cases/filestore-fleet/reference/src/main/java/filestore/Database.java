package filestore;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.HexFormat;
import javax.naming.InitialContext;
import javax.naming.NamingException;
import javax.sql.DataSource;

/** The access to the database, which holds a connection only for a statement. */
@WebListener
public class Database implements ServletContextListener {

    public record Client(String name, boolean canWrite) {
    }

    public record Usage(long requests, long bytes) {
    }

    @Override
    public void contextInitialized(ServletContextEvent event) {
        try (Connection connection = connect(); Statement statement = connection.createStatement()) {
            statement.execute("CREATE TABLE IF NOT EXISTS clients (name text PRIMARY KEY, key_hash text NOT NULL UNIQUE,"
                + " can_write boolean NOT NULL DEFAULT false)");
            statement.execute("CREATE TABLE IF NOT EXISTS requests (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, client text,"
                + " method text NOT NULL, path text NOT NULL, status integer NOT NULL, bytes bigint NOT NULL, started_at timestamptz NOT NULL)");
        }
        catch (SQLException e) {
            throw new IllegalStateException("cannot create the tables", e);
        }
    }

    private static Connection connect() throws SQLException {
        try {
            return ((DataSource) new InitialContext().lookup("java:comp/env/jdbc/main")).getConnection();
        }
        catch (NamingException e) {
            throw new SQLException("no data source", e);
        }
    }

    static Client client(String key) throws SQLException {
        if (key == null)
            return null;
        try (Connection connection = connect();
             PreparedStatement query = connection.prepareStatement("SELECT name, can_write FROM clients WHERE key_hash = ?")) {
            query.setString(1, HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(key.getBytes(StandardCharsets.UTF_8))));
            try (ResultSet result = query.executeQuery()) {
                return result.next() ? new Client(result.getString(1), result.getBoolean(2)) : null;
            }
        }
        catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    static void log(String client, String method, String path, int status, long bytes, Instant started) throws SQLException {
        try (Connection connection = connect(); PreparedStatement insert = connection.prepareStatement(
                "INSERT INTO requests (client, method, path, status, bytes, started_at) VALUES (?, ?, ?, ?, ?, ?)")) {
            insert.setString(1, client);
            insert.setString(2, method);
            insert.setString(3, path.replace("\0", ""));
            insert.setInt(4, status);
            insert.setLong(5, bytes);
            insert.setTimestamp(6, Timestamp.from(started));
            insert.executeUpdate();
        }
    }

    static Usage usage(String client) throws SQLException {
        try (Connection connection = connect();
             PreparedStatement query = connection.prepareStatement("SELECT count(*), coalesce(sum(bytes), 0) FROM requests WHERE client = ?")) {
            query.setString(1, client);
            try (ResultSet result = query.executeQuery()) {
                result.next();
                return new Usage(result.getLong(1), result.getLong(2));
            }
        }
    }
}
