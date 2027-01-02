package conduit;

import com.fasterxml.jackson.annotation.JsonInclude;

import java.util.List;

/** An article, as it is given back, where the body is null in lists. */
public record Article(String slug, String title, String description, @JsonInclude(JsonInclude.Include.NON_NULL) String body, List<String> tagList,
    String createdAt, String updatedAt, boolean favorited, long favoritesCount, Profile author) {
}
