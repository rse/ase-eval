---
Type:      text/vnd.ase.task
Id:        c1-users
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Users and Profiles of Conduit

##  SPECIFICATION (WHAT)

-   [ ] IFC: **JSON**: All requests and answers below `/api` are JSON. A
    request has its data in an object with one key (like `{"user":
    {...}}`), and ignores unknown keys. An answer contains exactly the keys
    given here, also if their value is `null`.

-   [ ] IFC: **Errors**: An error is answered with `{"errors": {"<field>":
    ["<message>", ...]}}`. If several fields are wrong, all of them are
    there.

-   [ ] IFC: **Token**: A user is known by the header `Authorization: Token
    <token>`. The token is a JWT, signed by HS256 with the secret
    `conduit.jwt.secret`, and is valid for 24 hours. It stays valid if the
    user gets another name or email address.

-   [ ] IFC: **Missing Token**: A request which needs a user is answered
    with 401 and `{"errors": {"token": ["is missing"]}}` if the header is
    missing. If its token is wrong (of any other form, with another
    signature or algorithm, or expired), the message is `is invalid`. This
    is checked before everything else. A request which only can have a user
    works without one, and a wrong token is answered with 401 there, too.

-   [ ] IFC: **User Object**: `{"user": {...}}` with the keys `username`,
    `email`, `bio`, `image`, and `token` (a valid token of this user).
    `bio` and `image` are `null` for a new user.

-   [ ] IFC: **Register**: `POST /api/users` with `username`, `email`, and
    `password` adds a user, and answers 201 with the user object.

-   [ ] DOM: **Checks of Users**: A field which is missing, `null`, or blank
    is answered with 422 and the message `can't be blank`, an email
    address which is not of the form `<text>@<domain>` with 422 and `is
    invalid`, and a password with fewer than 8 characters with 422 and `is
    too short (minimum is 8 characters)`. Each field has only its first
    fitting message.

-   [ ] DOM: **Unique Users**: A `username` or `email` which another user
    has is answered with 409 and `has already been taken`, in upper or
    lower case. This also holds for requests at the same time. It is
    checked only if all fields are right.

-   [ ] IFC: **Login**: `POST /api/users/login` with `email` and `password`
    answers 200 with the user object. Blank fields and a wrong form of the
    email address are answered as above, and a wrong email address or
    password with 401 and `{"errors": {"credentials": ["invalid"]}}`.

-   [ ] DOM: **Passwords**: Passwords are stored only as a BCrypt hash, and
    all their characters count, also of long ones. As BCrypt only uses the
    first 72 bytes, it gets the SHA-256 of the password in Base64.

-   [ ] IFC: **Current User**: `GET /api/user` needs a user, and answers
    with the user object.

-   [ ] IFC: **Change User**: `PUT /api/user` needs a user, changes the
    given ones of `username`, `email`, `password`, `bio`, and `image`, and
    answers 200 with the user object. A missing key changes nothing. The
    checks are as for a new user, where a `null` or blank `username`,
    `email`, or `password` is answered with 422. A `null` or empty `bio` or
    `image` removes the value, which is `null` then.

-   [ ] IFC: **Profile**: `GET /api/profiles/<username>` can have a user,
    and answers with `{"profile": {...}}` with the keys `username`, `bio`,
    `image`, and `following` (whether the user of the request follows this
    user, `false` without one). An unknown name is answered with 404 and
    `{"errors": {"profile": ["not found"]}}`.

-   [ ] IFC: **Follow**: `POST` and `DELETE` of
    `/api/profiles/<username>/follow` need a user, who follows the other
    user from then on, or does not any more. Both answer 200 with the
    profile, also if this was so before.

##  CONSTRAINTS

-   [ ] CON: **No New Dependencies**: The dependencies in `pom.xml` stay as
    they are.

##  TESTS

-   [ ] TST: **Tests**: `mvn verify` passes, and tests the registration, the
    login, and wrong tokens.
