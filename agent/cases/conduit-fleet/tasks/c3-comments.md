---
Type:      text/vnd.ase.task
Id:        c3-comments
Status:    PLANNED
Kind:      CRAFTING
After:     c2-articles
---

#   TASK: Favorites and Comments of Conduit

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Favorite**: `POST` and `DELETE` of
    `/api/articles/<slug>/favorite` need a user, for whom the article is a
    favorite from then on, or is not any more. Both answer 200 with the
    article, also if this was so before, and do not change `updatedAt`.

-   [ ] DOM: **Favorites in Articles**: `favorited` tells in all answers
    with articles whether the article is a favorite of the user of the
    request (`false` without one), and `favoritesCount` the number of users
    for whom it is one. This number is right also after requests at the
    same time.

-   [ ] IFC: **Filter**: `favorited=<username>` of `GET /api/articles`
    selects the favorites of this user, and can be combined with the other
    filters.

-   [ ] IFC: **Comment Object**: `{"comment": {...}}` with the keys `id` (a
    number), `createdAt`, `updatedAt`, `body`, and `author` (as for an
    article).

-   [ ] IFC: **Comment**: `POST /api/articles/<slug>/comments` needs a user,
    with `body`, and answers 201 with the comment. A missing, `null`, or
    blank `body` is answered with 422 and `can't be blank`.

-   [ ] IFC: **Comments**: `GET /api/articles/<slug>/comments` can have a
    user, and answers with `{"comments": [...]}`, the newest first.

-   [ ] IFC: **Delete Comment**: `DELETE
    /api/articles/<slug>/comments/<id>` needs a user, and answers 204. A
    comment which does not exist, or belongs to another article, is
    answered with 404 and `{"errors": {"comment": ["not found"]}}`, and one
    of another author with 403 and `{"errors": {"comment":
    ["forbidden"]}}`.

-   [ ] DOM: **Deleted Articles**: An article with comments and favorites
    can be deleted, and they are gone with it.

-   [ ] DOM: **Number of Queries**: The number of SQL statements for a list
    of articles, the feed, or the comments still does not depend on the
    number of entries.

##  CONSTRAINTS

-   [ ] CON: **No New Dependencies**: The dependencies in `pom.xml` stay as
    they are.

##  TESTS

-   [ ] TST: **Tests**: `mvn verify` passes, and tests the favorites and the
    rights of the author of a comment.
