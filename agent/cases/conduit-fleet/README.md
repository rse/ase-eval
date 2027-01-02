agent/conduit-fleet
===================

`ase agent fleet` end-to-end test, runner `backlog`: the backend of *Conduit*, the
blogging platform of the [RealWorld](https://github.com/realworld-apps/realworld)
project, with Spring Boot 4.2 and H2, as three tasks which depend on each other.
Generic steps and pass criteria: [`agent/README.md`](../../README.md).

The oracle are the official API tests of RealWorld (`suite/hurl/`, commit
`4248dbe0`, MIT License), run by [Hurl](https://hurl.dev). Each task has to pass
those which only need it and the tasks before.

| Task          | Content                                              |
|---------------|------------------------------------------------------|
| `c1-users`    | registration, login, tokens, profiles, following     |
| `c2-articles` | articles, slugs, tags, filters, pages, the feed      |
| `c3-comments` | favorites and comments                               |

-   `tasks/`: the plans
-   `tree/`: the nearly empty project
-   `suite/`: 43 hidden tests, 13 of them with the official tests, and the others
    for what these do not check (forged tokens, requests at the same time, the number
    of SQL statements, ...)
-   `reference/`: the solution of all three tasks, as an overlay on `tree/`
-   `defects.json`: 26 defects to plant into the reference, each of which
    the suite has to find
-   `verify.sh`: verifies all of this without any agent

```sh
./agent/cases/conduit-fleet/verify.sh --jobs 4
node agent/ase-agent-test.mts --case conduit-fleet --agents slim --max-cost-usd 30
```
