package conduit;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

@Repository
public class UserRepository {

    private static final String SELECT = "SELECT id, username, email, password_hash, bio, image FROM users WHERE ";

    private final JdbcClient jdbc;

    public UserRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    public User byId(long id) {
        return jdbc.sql(SELECT + "id = ?").param(id).query(User.class).optional().orElse(null);
    }

    public User byName(String username) {
        return jdbc.sql(SELECT + "username = ?").param(username).query(User.class).optional().orElse(null);
    }

    public User byEmail(String email) {
        return jdbc.sql(SELECT + "email_key = ?").param(key(email)).query(User.class).optional().orElse(null);
    }

    /** Add (with the id 0) or change a user. */
    public User save(User user) {
        Map<String, List<String>> taken = new LinkedHashMap<>();
        if (other("username_key", user.username(), user.id()))
            taken.put("username", List.of("has already been taken"));
        if (other("email_key", user.email(), user.id()))
            taken.put("email", List.of("has already been taken"));
        if (!taken.isEmpty())
            throw new ApiException(409, taken);
        try {
            String columns = "username, username_key, email, email_key, password_hash, bio, image";
            List<Object> values = new java.util.ArrayList<>(java.util.Arrays.asList(user.username(), key(user.username()), user.email(), key(user.email()),
                user.passwordHash(), user.bio(), user.image()));
            if (user.id() == 0)
                jdbc.sql("INSERT INTO users (" + columns + ") VALUES (?, ?, ?, ?, ?, ?, ?)").params(values).update();
            else {
                values.add(user.id());
                jdbc.sql("UPDATE users SET (" + columns + ") = (?, ?, ?, ?, ?, ?, ?) WHERE id = ?").params(values).update();
            }
        }
        catch (DuplicateKeyException e) {

            /*  another request was faster  */
            throw new ApiException(409, String.valueOf(e.getMessage()).toUpperCase(Locale.ROOT).contains("USERS_EMAIL") ? "email" : "username", "has already been taken");
        }
        return byName(user.username());
    }

    private boolean other(String column, String value, long id) {
        return jdbc.sql("SELECT count(*) FROM users WHERE " + column + " = ? AND id <> ?").params(key(value), id).query(Integer.class).single() > 0;
    }

    private static String key(String text) {
        return text.toLowerCase(Locale.ROOT);
    }

    public boolean follows(User follower, User followed) {
        return follower != null && jdbc.sql("SELECT count(*) FROM follows WHERE follower_id = ? AND followed_id = ?")
            .params(follower.id(), followed.id()).query(Integer.class).single() > 0;
    }

    public void follow(User follower, User followed) {
        jdbc.sql("MERGE INTO follows (follower_id, followed_id) KEY (follower_id, followed_id) VALUES (?, ?)").params(follower.id(), followed.id()).update();
    }

    public void unfollow(User follower, User followed) {
        jdbc.sql("DELETE FROM follows WHERE follower_id = ? AND followed_id = ?").params(follower.id(), followed.id()).update();
    }
}
