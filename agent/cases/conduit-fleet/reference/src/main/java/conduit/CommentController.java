package conduit;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.databind.JsonNode;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/articles/{slug}/comments")
public class CommentController {

    /** The content of a comment object. */
    public record Comment(long id, String createdAt, String updatedAt, String body, Profile author) {
    }

    private final ArticleRepository articles;
    private final JdbcClient        jdbc;
    private final Tokens            tokens;

    public CommentController(ArticleRepository articles, JdbcClient jdbc, Tokens tokens) {
        this.articles = articles;
        this.jdbc     = jdbc;
        this.tokens   = tokens;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String, Comment> add(HttpServletRequest http, @PathVariable String slug, @RequestBody JsonNode request) {
        User                     user    = tokens.need(http);
        ArticleRepository.Stored article = articles.bySlug(slug);
        Fields                   fields  = new Fields(request, "comment");
        fields.needText(false, "body");
        fields.check();
        GeneratedKeyHolder key = new GeneratedKeyHolder();
        jdbc.sql("INSERT INTO comments (article_id, author_id, body, created_at) VALUES (?, ?, ?, ?)")
            .params(article.id(), user.id(), fields.text("body"), System.currentTimeMillis()).update(key, "id");
        return Map.of("comment", find("c.id = ?", key.getKey().longValue(), user).get(0));
    }

    @GetMapping
    public Map<String, List<Comment>> list(HttpServletRequest http, @PathVariable String slug) {
        User reader = tokens.find(http);
        return Map.of("comments", find("c.article_id = ?", articles.bySlug(slug).id(), reader));
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(HttpServletRequest http, @PathVariable String slug, @PathVariable long id) {
        User user    = tokens.need(http);
        long article = articles.bySlug(slug).id();
        long author  = jdbc.sql("SELECT author_id FROM comments WHERE id = ? AND article_id = ?").params(id, article).query(Long.class).optional()
            .orElseThrow(() -> new ApiException(404, "comment", "not found"));
        if (author != user.id())
            throw new ApiException(403, "comment", "forbidden");
        jdbc.sql("DELETE FROM comments WHERE id = ?").param(id).update();
    }

    private List<Comment> find(String where, long value, User reader) {
        return jdbc.sql("SELECT c.id, c.created_at, c.body, u.username, u.bio, u.image,"
            + " EXISTS (SELECT 1 FROM follows w WHERE w.follower_id = ? AND w.followed_id = u.id) FROM comments c JOIN users u ON u.id = c.author_id WHERE "
            + where + " ORDER BY c.created_at DESC, c.id DESC").params(reader == null ? 0L : reader.id(), value)
            .query((row, number) -> new Comment(row.getLong(1), ArticleRepository.time(row.getLong(2)), ArticleRepository.time(row.getLong(2)), row.getString(3),
                new Profile(row.getString(4), row.getString(5), row.getString(6), row.getBoolean(7)))).list();
    }
}
