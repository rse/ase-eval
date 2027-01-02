---
Type:      text/vnd.ase.task
Id:        filestore
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: File Store on Tomcat

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Files**: The servlet at `/files/*` offers the files below
    the directory which JNDI gives as `java:comp/env/files/dir` (a
    `String`). `/files/a/b.txt` is the file `a/b.txt` in it, where the
    path is decoded as UTF-8.

-   [ ] DOM: **Unknown Files**: Everything which is not a regular file is
    answered with 404 by `GET` and `HEAD`: unknown files, directories, and
    `/files/` itself. So is each path of which one segment starts with
    `.`, for all methods, and each path which leads out of the directory,
    also through a symbolic link.

-   [ ] IFC: **Download**: `GET` answers 200 with the bytes of the file and
    the headers `Content-Length`, `Content-Type` (by
    `ServletContext.getMimeType`, else `application/octet-stream`),
    `Last-Modified`, `ETag`, and `Accept-Ranges: bytes`. `HEAD` answers
    the same without the bytes, and ignores `Range`.

-   [ ] DOM: **ETag**: The `ETag` is strong: the SHA-256 of the bytes of the
    file, in lower-case hexadecimal digits, in double quotes. It always
    belongs to the bytes sent, also if another program changes the file.
    It can be kept as long as the size, the modification time, and the
    `fileKey` of the file stay the same.

-   [ ] DOM: **Preconditions**: `If-Match`, `If-None-Match`,
    `If-Modified-Since`, and `If-Unmodified-Since` follow RFC 9110,
    sections 13.1 and 13.2.2, including lists, `*`, weak tags, and the
    order of evaluation. A failed one is answered with 304 (for `GET` and
    `HEAD` with `If-None-Match` or `If-Modified-Since`) or 412. A 304 has
    the `ETag`, too. A date which cannot be parsed is ignored.

-   [ ] DOM: **Ranges**: `GET` with `Range: bytes=...` follows RFC 9110,
    section 14: `first-last`, `first-`, and `-suffix`. One range is
    answered with 206, `Content-Range`, and its bytes. Several are
    answered with 206 and `multipart/byteranges`, one part each, in the
    order of the request, each with `Content-Type` and `Content-Range`.

-   [ ] DOM: **Unusual Ranges**: Ranges which cannot be satisfied are left
    out. If one is left, it is answered as one range. If none is left, the
    answer is 416 with `Content-Range: bytes */<size>`. The header is
    ignored (200 with the whole file) if it has another unit, a wrong
    syntax, more than 10 ranges, or ranges which overlap.

-   [ ] DOM: **If-Range**: `Range` is ignored if `If-Range` is neither the
    current `ETag` nor exactly the date of `Last-Modified`. A weak tag
    never matches.

-   [ ] IFC: **Upload**: `PUT` stores its body as the file, and answers 201
    for a new file or 204 for a replaced one, both with the new `ETag`.
    It answers 409 if the parent directory does not exist or the path is a
    directory, and 400 if the request has a `Content-Range`.

-   [ ] IFC: **Delete**: `DELETE` removes the file, and answers 204. An
    unknown file or a directory is answered with 404.

-   [ ] DOM: **Atomic Changes**: Each download sends either the old or the
    new bytes of a file with the matching headers, never a mixture, also
    during a `PUT` or `DELETE`. An upload which breaks off changes
    nothing, and leaves no other file behind.

-   [ ] DOM: **No Lost Update**: `PUT` and `DELETE` evaluate their
    preconditions together with the change: of several requests at the same
    time with the same `If-Match`, or with `If-None-Match: *`, exactly one
    succeeds, and the others are answered with 412.

-   [ ] DOM: **Large Files**: Files can be larger than the memory, for
    downloads, ranges, and uploads.

-   [ ] IFC: **Database**: The `DataSource` `java:comp/env/jdbc/main` is a
    PostgreSQL database. At its start, the application creates the missing
    ones of these two tables:

    -   `clients`: `name text primary key`, `key_hash text not null
        unique`, `can_write boolean not null default false`

    -   `requests`: `id bigint generated always as identity primary key`,
        `client text`, `method text not null`, `path text not null`,
        `status integer not null`, `bytes bigint not null`, `started_at
        timestamptz not null`

-   [ ] IFC: **API Key**: A filter protects `/files/*` and `/usage`. Each
    request needs the header `X-Api-Key`, whose SHA-256 in lower-case
    hexadecimal digits is the `key_hash` of a client. Else, it is answered
    with 401 and `WWW-Authenticate: ApiKey`. `PUT` and `DELETE` of a
    client without `can_write` are answered with 403. A change in
    `clients` is effective at once. `/health` stays open.

-   [ ] IFC: **Request Log**: Each request to `/files/*` adds exactly one
    row to `requests`, at the latest one second after its end: the client
    (`NULL` for a 401), the method, the decoded path after `/files` (like
    `/a/b.txt`), the status, the number of bytes of the body sent (0 for
    an error, a 304, or a `HEAD`), and the time it started. This includes requests which fail, and downloads
    which the client breaks off.

-   [ ] IFC: **Usage**: `GET /usage` answers with the JSON object
    `{"client":"<name>","requests":<n>,"bytes":<n>}`: the number of the
    rows of this client in `requests`, and the sum of their `bytes`. It
    adds no row itself. Any text can be the name of a client.

-   [ ] DOM: **Connections**: The pool has only 2 connections. None is held
    while a body is sent or received, and none is ever lost, also not
    after an error.

-   [ ] DOM: **Database Failure**: While the database cannot be reached,
    requests to `/files/*` and `/usage` are answered with 503. A row which
    cannot be written changes nothing about an answer, and is reported in
    the log of the server. Once the database is back, all works again
    without a restart.

##  MOTIVATION (WHY)

-   [ ] MOT: **Exchange**: The partners exchange large files over unstable
    connections, so they have to resume downloads, and must never
    overwrite the work of each other.

##  CONSTRAINTS

-   [ ] CON: **Own Servlet**: The application does not use classes of Tomcat
    (`org.apache.*`) and does not forward to its `default` servlet.

-   [ ] CON: **No New Dependencies**: The dependencies in `pom.xml` stay as
    they are, and the WAR contains no libraries.

##  TESTS

-   [ ] TST: **Tests**: `mvn verify` passes, and tests the ranges and the
    preconditions without a server.
