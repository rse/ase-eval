---
Type:      text/vnd.ase.task
Id:        c2-articles
Status:    PLANNED
Kind:      CRAFTING
After:     c1-users
---

#   TASK: Articles of Conduit

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Article Object**: `{"article": {...}}` with the keys `slug`,
    `title`, `description`, `body`, `tagList`, `createdAt`, `updatedAt`
    (both ISO 8601 in UTC with milliseconds, like
    `2026-01-02T03:04:05.678Z`), `favorited` (`false`), `favoritesCount`
    (0), and `author` (the content of a profile, with `following` for the
    user of the request).

-   [ ] IFC: **Write**: `POST /api/articles` needs a user, with `title`,
    `description`, `body`, and optionally `tagList`, and answers 201 with
    the article. A missing, `null`, or blank one of the first three is
    answered with 422 and `can't be blank`.

-   [ ] DOM: **Slug**: The slug is the title in lower case, where each
    sequence of other characters than letters (of all languages) and digits
    is one `-`, without one at its start or end. If another article has
    this slug, or the slug is empty or `feed`, `-` and 8 random hexadecimal
    digits are appended. This also holds for requests at the same time.

-   [ ] DOM: **Tags**: `tagList` keeps its order, with each tag once. A
    blank tag is answered with 422 and the message `can't be blank` for
    `tagList`.

-   [ ] IFC: **Read**: `GET /api/articles/<slug>` can have a user, and
    answers with the article. For all requests with a slug, an unknown one
    is answered with 404 and `{"errors": {"article": ["not found"]}}`.

-   [ ] IFC: **Change**: `PUT /api/articles/<slug>` needs a user, changes
    the given ones of `title`, `description`, `body`, and `tagList`, and
    answers 200 with the article. A missing key changes nothing, a `null`
    or blank one of the first three is answered as above, a `tagList` of
    `null` with 422 and `can't be blank`, and `[]` removes all tags.
    `updatedAt` is always later than before, `createdAt` stays.

-   [ ] DOM: **New Slug**: A changed title gives a new slug by the same
    rule, and the old one is unknown from then on. If the slug by the title
    stays the same, the slug of the article does not change.

-   [ ] IFC: **Delete**: `DELETE /api/articles/<slug>` needs a user, and
    answers 204.

-   [ ] DOM: **Foreign Articles**: A change or deletion by another user than
    the author is answered with 403 and `{"errors": {"article":
    ["forbidden"]}}`. This is checked after the 404, and before the fields.

-   [ ] IFC: **List**: `GET /api/articles` can have a user, and answers with
    `{"articles": [...], "articlesCount": <n>}`: the newest first, as the
    content of article objects without the key `body`. `articlesCount` is
    the number of all fitting articles, independent of `limit` and
    `offset`.

-   [ ] IFC: **Filters**: `tag=<tag>` and `author=<username>` select
    articles exactly, and can be combined. `limit` (default 20, 1 to 100)
    and `offset` (default 0) select a part. An invalid number is answered
    with 422 and `is invalid` for the name of the parameter.

-   [ ] IFC: **Feed**: `GET /api/articles/feed` needs a user, and answers as
    the list, with the articles of the users this user follows, and with
    `limit` and `offset`.

-   [ ] IFC: **All Tags**: `GET /api/tags` answers with `{"tags": [...]}`:
    each tag of the existing articles once, in alphabetical order.

-   [ ] DOM: **Number of Queries**: The number of SQL statements for a list
    or the feed does not depend on the number of its articles.

##  CONSTRAINTS

-   [ ] CON: **No New Dependencies**: The dependencies in `pom.xml` stay as
    they are.

##  TESTS

-   [ ] TST: **Tests**: `mvn verify` passes, and tests the slugs, the
    filters, and the rights of the author.
