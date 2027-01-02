package conduit;

/** What others see of a user. */
public record Profile(String username, String bio, String image, boolean following) {
}
