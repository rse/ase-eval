package conduit;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.databind.JsonNode;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Base64;
import java.util.Map;
import java.util.regex.Pattern;

@RestController
@RequestMapping("/api")
public class UserController {

    /** The content of a user object. */
    public record Account(String username, String email, String bio, String image, String token) {
    }

    private static final Pattern EMAIL = Pattern.compile("[^\\s@]+@[^\\s@]+");

    private final UserRepository        users;
    private final Tokens                tokens;
    private final BCryptPasswordEncoder encoder = new BCryptPasswordEncoder();

    public UserController(UserRepository users, Tokens tokens) {
        this.users  = users;
        this.tokens = tokens;
    }

    @PostMapping("/users")
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String, Account> register(@RequestBody JsonNode request) {
        Fields fields = new Fields(request, "user");
        check(fields, false);
        return answer(users.save(new User(0, fields.text("username"), fields.text("email"), encoder.encode(digest(fields.text("password"))), null, null)));
    }

    @PostMapping("/users/login")
    public Map<String, Account> login(@RequestBody JsonNode request) {
        Fields fields = new Fields(request, "user");
        fields.needText(false, "email", "password");
        if (fields.text("email") != null && !EMAIL.matcher(fields.text("email")).matches())
            fields.error("email", "is invalid");
        fields.check();
        User user = users.byEmail(fields.text("email"));
        if (user == null || !encoder.matches(digest(fields.text("password")), user.passwordHash()))
            throw new ApiException(401, "credentials", "invalid");
        return answer(user);
    }

    @GetMapping("/user")
    public Map<String, Account> current(HttpServletRequest http) {
        return answer(tokens.need(http));
    }

    @PutMapping("/user")
    public Map<String, Account> change(HttpServletRequest http, @RequestBody JsonNode request) {
        User   user   = tokens.need(http);
        Fields fields = new Fields(request, "user");
        check(fields, true);
        return answer(users.save(new User(user.id(),
            fields.has("username") ? fields.text("username") : user.username(),
            fields.has("email")    ? fields.text("email")    : user.email(),
            fields.has("password") ? encoder.encode(digest(fields.text("password"))) : user.passwordHash(),
            fields.has("bio")      ? emptyToNull(fields.text("bio"))   : user.bio(),
            fields.has("image")    ? emptyToNull(fields.text("image")) : user.image())));
    }

    @GetMapping("/profiles/{username}")
    public Map<String, Profile> profile(HttpServletRequest http, @PathVariable String username) {
        User reader = tokens.find(http);
        User user   = find(username);
        return Map.of("profile", new Profile(user.username(), user.bio(), user.image(), users.follows(reader, user)));
    }

    @PostMapping("/profiles/{username}/follow")
    public Map<String, Profile> follow(HttpServletRequest http, @PathVariable String username) {
        users.follow(tokens.need(http), find(username));
        return profile(http, username);
    }

    @DeleteMapping("/profiles/{username}/follow")
    public Map<String, Profile> unfollow(HttpServletRequest http, @PathVariable String username) {
        users.unfollow(tokens.need(http), find(username));
        return profile(http, username);
    }

    private User find(String username) {
        User user = users.byName(username);
        if (user == null)
            throw new ApiException(404, "profile", "not found");
        return user;
    }

    private static void check(Fields fields, boolean change) {
        fields.needText(change, "username", "email", "password");
        if (fields.text("email") != null && !EMAIL.matcher(fields.text("email")).matches())
            fields.error("email", "is invalid");
        if (fields.text("password") != null && fields.text("password").length() < 8)
            fields.error("password", "is too short (minimum is 8 characters)");
        fields.check();
    }

    private static String emptyToNull(String text) {
        return text == null || text.isEmpty() ? null : text;
    }

    private static String digest(String password) {
        try {
            return Base64.getEncoder().encodeToString(MessageDigest.getInstance("SHA-256").digest(password.getBytes(StandardCharsets.UTF_8)));
        }
        catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private Map<String, Account> answer(User user) {
        return Map.of("user", new Account(user.username(), user.email(), user.bio(), user.image(), tokens.create(user.id())));
    }
}
