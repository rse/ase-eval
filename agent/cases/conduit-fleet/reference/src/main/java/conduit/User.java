package conduit;

/** A user, as stored. */
public record User(long id, String username, String email, String passwordHash, String bio, String image) {
}
