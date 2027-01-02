package conduit;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import tools.jackson.databind.JsonNode;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class ArticleController {

    private final ArticleRepository articles;
    private final Tokens            tokens;

    public ArticleController(ArticleRepository articles, Tokens tokens) {
        this.articles = articles;
        this.tokens   = tokens;
    }

    @PostMapping("/articles")
    @ResponseStatus(HttpStatus.CREATED)
    public Map<String, Article> add(HttpServletRequest http, @RequestBody JsonNode request) {
        User         user   = tokens.need(http);
        Fields       fields = new Fields(request, "article");
        fields.needText(false, "title", "description", "body");
        List<String> tags   = tags(fields);
        fields.check();
        return answer(articles.add(user, fields.text("title"), fields.text("description"), fields.text("body"), tags == null ? List.of() : tags), user);
    }

    @GetMapping("/articles/{slug}")
    public Map<String, Article> get(HttpServletRequest http, @PathVariable String slug) {
        User reader = tokens.find(http);
        articles.bySlug(slug);
        return answer(slug, reader);
    }

    @PutMapping("/articles/{slug}")
    public Map<String, Article> change(HttpServletRequest http, @PathVariable String slug, @RequestBody JsonNode request) {
        User                     user    = tokens.need(http);
        ArticleRepository.Stored article = own(slug, user);
        Fields                   fields  = new Fields(request, "article");
        fields.needText(true, "title", "description", "body");
        List<String>             tags    = tags(fields);
        fields.check();
        return answer(articles.change(article, fields.has("title") ? fields.text("title") : article.title(),
            fields.has("description") ? fields.text("description") : article.description(), fields.has("body") ? fields.text("body") : article.body(), tags), user);
    }

    @DeleteMapping("/articles/{slug}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void delete(HttpServletRequest http, @PathVariable String slug) {
        articles.delete(own(slug, tokens.need(http)));
    }

    @PostMapping("/articles/{slug}/favorite")
    public Map<String, Article> favorite(HttpServletRequest http, @PathVariable String slug) {
        User user = tokens.need(http);
        articles.favorite(articles.bySlug(slug), user);
        return answer(slug, user);
    }

    @DeleteMapping("/articles/{slug}/favorite")
    public Map<String, Article> unfavorite(HttpServletRequest http, @PathVariable String slug) {
        User user = tokens.need(http);
        articles.unfavorite(articles.bySlug(slug), user);
        return answer(slug, user);
    }

    @GetMapping("/articles")
    public Map<String, Object> list(HttpServletRequest http, @RequestParam(required = false) String tag, @RequestParam(required = false) String author,
            @RequestParam(required = false) String favorited, @RequestParam(defaultValue = "20") String limit, @RequestParam(defaultValue = "0") String offset) {
        User                reader = tokens.find(http);
        Map<String, Object> params = new HashMap<>();
        String              where  = "true";
        if (tag != null) {
            where += " AND EXISTS (SELECT 1 FROM article_tags t WHERE t.article_id = a.id AND t.tag = :tag)";
            params.put("tag", tag);
        }
        if (author != null) {
            where += " AND u.username = :author";
            params.put("author", author);
        }
        if (favorited != null) {
            where += " AND EXISTS (SELECT 1 FROM favorites f JOIN users v ON v.id = f.user_id WHERE f.article_id = a.id AND v.username = :favorited)";
            params.put("favorited", favorited);
        }
        return page(where, params, reader, limit, offset);
    }

    @GetMapping("/articles/feed")
    public Map<String, Object> feed(HttpServletRequest http, @RequestParam(defaultValue = "20") String limit, @RequestParam(defaultValue = "0") String offset) {
        User reader = tokens.need(http);
        return page("EXISTS (SELECT 1 FROM follows x WHERE x.follower_id = :me AND x.followed_id = a.author_id)", Map.of("me", reader.id()), reader, limit, offset);
    }

    @GetMapping("/tags")
    public Map<String, List<String>> allTags() {
        return Map.of("tags", articles.tags());
    }

    private Map<String, Object> page(String where, Map<String, Object> params, User reader, String limit, String offset) {
        int size  = number("limit", limit, 1, 100);
        int start = number("offset", offset, 0, Integer.MAX_VALUE);
        Map<String, Object> answer = new LinkedHashMap<>();
        answer.put("articles", articles.find(where, params, reader, false, size, start));
        answer.put("articlesCount", articles.count(where, params));
        return answer;
    }

    private static int number(String name, String text, int least, int most) {
        try {
            int number = Integer.parseInt(text);
            if (number >= least && number <= most)
                return number;
        }
        catch (NumberFormatException e) {
            /*  answered below  */
        }
        throw new ApiException(422, name, "is invalid");
    }

    private ArticleRepository.Stored own(String slug, User user) {
        ArticleRepository.Stored article = articles.bySlug(slug);
        if (article.authorId() != user.id())
            throw new ApiException(403, "article", "forbidden");
        return article;
    }

    /** The tags of a request, or null if there are none. */
    private static List<String> tags(Fields fields) {
        if (!fields.has("tagList"))
            return null;
        LinkedHashSet<String> tags = new LinkedHashSet<>();
        if (!fields.node("tagList").isArray())
            fields.error("tagList", "can't be blank");
        for (JsonNode tag : fields.node("tagList"))
            if (tag.isNull() || tag.asString().isBlank())
                fields.error("tagList", "can't be blank");
            else
                tags.add(tag.asString());
        return new ArrayList<>(tags);
    }

    private Map<String, Article> answer(String slug, User reader) {
        return Map.of("article", articles.find("a.slug = :slug", Map.of("slug", slug), reader, true, 1, 0).get(0));
    }
}
