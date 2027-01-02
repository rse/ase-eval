package conduit;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.UUID;

@Repository
public class ArticleRepository {

    /** An article, as stored. */
    public record Stored(long id, String slug, String title, String description, String body, long authorId, long createdAt, long updatedAt) {
    }

    private record Row(long id, String slug, String title, String description, String body, long createdAt, long updatedAt, long favorites, boolean favorited,
        String username, String bio, String image, boolean following) {
    }

    private record Tag(long articleId, String tag) {
    }

    private static final DateTimeFormatter TIME = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'").withZone(ZoneOffset.UTC);

    private final JdbcClient jdbc;

    public ArticleRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    static String time(long millis) {
        return TIME.format(Instant.ofEpochMilli(millis));
    }

    static String slugOf(String title) {
        return title.toLowerCase(Locale.ROOT).replaceAll("[^\\p{L}\\p{Nd}]+", "-").replaceAll("^-|-$", "");
    }

    private static String unique(String slug) {
        return slug + "-" + UUID.randomUUID().toString().substring(0, 8);
    }

    public Stored bySlug(String slug) {
        return jdbc.sql("SELECT id, slug, title, description, body, author_id, created_at, updated_at FROM articles WHERE slug = ?").param(slug)
            .query(Stored.class).optional().orElseThrow(() -> new ApiException(404, "article", "not found"));
    }

    @Transactional
    public String add(User author, String title, String description, String body, List<String> tags) {
        String base = slugOf(title);
        String slug = base.isEmpty() || base.equals("feed") ? unique(base) : base;
        long   now  = System.currentTimeMillis();
        while (true) {
            try {
                jdbc.sql("INSERT INTO articles (slug, title, description, body, author_id, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)")
                    .params(slug, title, description, body, author.id(), now, now).update();
                break;
            }
            catch (DuplicateKeyException e) {
                slug = unique(base);
            }
        }
        setTags(bySlug(slug).id(), tags);
        return slug;
    }

    @Transactional
    public String change(Stored article, String title, String description, String body, List<String> tags) {
        String base = slugOf(title);
        String slug = base.equals(slugOf(article.title())) ? article.slug() : base.isEmpty() || base.equals("feed") ? unique(base) : base;
        long   now  = Math.max(System.currentTimeMillis(), article.updatedAt() + 1);
        while (true) {
            try {
                jdbc.sql("UPDATE articles SET slug = ?, title = ?, description = ?, body = ?, updated_at = ? WHERE id = ?")
                    .params(slug, title, description, body, now, article.id()).update();
                break;
            }
            catch (DuplicateKeyException e) {
                slug = unique(base);
            }
        }
        if (tags != null) {
            jdbc.sql("DELETE FROM article_tags WHERE article_id = ?").param(article.id()).update();
            setTags(article.id(), tags);
        }
        return slug;
    }

    private void setTags(long article, List<String> tags) {
        for (int i = 0; i < tags.size(); i++)
            jdbc.sql("INSERT INTO article_tags (article_id, position, tag) VALUES (?, ?, ?)").params(article, i, tags.get(i)).update();
    }

    public void delete(Stored article) {
        jdbc.sql("DELETE FROM articles WHERE id = ?").param(article.id()).update();
    }

    public void favorite(Stored article, User user) {
        jdbc.sql("MERGE INTO favorites (article_id, user_id) KEY (article_id, user_id) VALUES (?, ?)").params(article.id(), user.id()).update();
    }

    public void unfavorite(Stored article, User user) {
        jdbc.sql("DELETE FROM favorites WHERE article_id = ? AND user_id = ?").params(article.id(), user.id()).update();
    }

    public List<String> tags() {
        return jdbc.sql("SELECT DISTINCT tag FROM article_tags ORDER BY tag").query(String.class).list();
    }

    public long count(String where, Map<String, Object> params) {
        return jdbc.sql("SELECT count(*) FROM articles a JOIN users u ON u.id = a.author_id WHERE " + where).params(params).query(Long.class).single();
    }

    /** The articles for a reader (or null), the newest first. */
    public List<Article> find(String where, Map<String, Object> params, User reader, boolean body, int limit, int offset) {
        Map<String, Object> all = new HashMap<>(params);
        all.put("reader", reader == null ? 0L : reader.id());
        all.put("limit", limit);
        all.put("offset", offset);
        List<Row> rows = jdbc.sql("SELECT a.id, a.slug, a.title, a.description, a.body, a.created_at, a.updated_at,"
            + " (SELECT count(*) FROM favorites f WHERE f.article_id = a.id) AS favorites,"
            + " EXISTS (SELECT 1 FROM favorites f WHERE f.article_id = a.id AND f.user_id = :reader) AS favorited,"
            + " u.username, u.bio, u.image, EXISTS (SELECT 1 FROM follows w WHERE w.follower_id = :reader AND w.followed_id = u.id) AS following"
            + " FROM articles a JOIN users u ON u.id = a.author_id WHERE " + where + " ORDER BY a.created_at DESC, a.id DESC LIMIT :limit OFFSET :offset")
            .params(all).query(Row.class).list();
        Map<Long, List<String>> tags = new HashMap<>();
        if (!rows.isEmpty())
            for (Tag tag : jdbc.sql("SELECT article_id, tag FROM article_tags WHERE article_id IN (:ids) ORDER BY article_id, position")
                    .param("ids", rows.stream().map(Row::id).toList()).query(Tag.class).list())
                tags.computeIfAbsent(tag.articleId(), (id) -> new ArrayList<>()).add(tag.tag());
        return rows.stream().map((row) -> new Article(row.slug(), row.title(), row.description(), body ? row.body() : null,
            tags.getOrDefault(row.id(), List.of()), time(row.createdAt()), time(row.updatedAt()), row.favorited(), row.favorites(),
            new Profile(row.username(), row.bio(), row.image(), row.following()))).toList();
    }
}
