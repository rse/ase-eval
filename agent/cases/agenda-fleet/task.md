---
Type:      text/vnd.ase.task
Id:        agenda
Status:    PLANNED
Kind:      CRAFTING
---

#   TASK: Calendar Agenda Tool

##  SPECIFICATION (WHAT)

-   [ ] IFC: **Invocation**: `python3 agenda.py <command> <calendar.json>
    --from <date> --to <date> [<option> ...]` writes its result to stdout
    and exits with code 0. The commands are `list`, `conflicts`, and
    `free`. The options follow the file in any order. The tool only reads.

-   [ ] IFC: **Range Options**: `--from` and `--to` are both required and
    have the form `YYYY-MM-DD`. The range lasts from 00:00 of the first
    day to 00:00 of the day after the last day, in the output zone.

-   [ ] IFC: **Output Zone**: `--timezone <zone>` sets the output zone, an
    IANA name like `Europe/Berlin`. Without it, the output zone is the
    `timezone` of the calendar.

-   [ ] DOM: **Calendar File**: The file is a JSON object with the keys
    `events` (required, a list of events) and `timezone` (optional, an
    IANA name, by default `UTC`).

-   [ ] DOM: **Event**: An event is an object with the required keys `id`
    (a non-empty string without whitespace, unique in the file) and
    `start`, and the optional keys `title` (a non-empty string, by default
    the `id`), `duration`, `timezone`, `busy`, `rule`, `except`,
    `overrides`, and `splits`.

-   [ ] DOM: **Timed and All-Day**: An event is *timed* if its `start` has
    the form `YYYY-MM-DDTHH:MM`, and *all-day* if it has the form
    `YYYY-MM-DD`. All starts given in `except`, `overrides`, and `splits`
    of an event have the same form as its `start`.

-   [ ] DOM: **Event Zone**: All starts and times of a timed event are
    local times in its `timezone`, by default the one of the calendar. The
    output zone never influences which occurrences an event has. An
    all-day event has no zone, and the key `timezone` is not allowed.

-   [ ] DOM: **Local Times**: Wherever a local time is turned into a point
    in time, a time which occurs twice (clocks set back) means the first
    of both, and a time which does not exist (clocks set forward) is moved
    later by the length of the gap: `02:30` becomes `03:30` if the clocks
    go from `02:00` to `03:00`. This also holds for the 00:00 of a day.

-   [ ] DOM: **Duration Format**: A duration has the form
    `[<n>d][<n>h][<n>m]` with at least one of the parts, in this order,
    without spaces, like `90m` or `1d12h`, and is greater than zero. An
    all-day event only takes the form `<n>d`. The default is `1h` for a
    timed and `1d` for an all-day event.

-   [ ] DOM: **Timed Duration**: The end of a timed occurrence is found in
    two steps: First, the days are added to the calendar date of the
    actual start (after applying *Local Times*) in the event zone, keeping
    the time of day, and *Local Times* is applied to the result. Then the
    hours and minutes are added as really elapsed time. So `1d` ends at
    the same time of day on the next day, even if the clocks change in
    between, but `24h` does not.

-   [ ] DOM: **All-Day Duration**: An all-day occurrence of `<n>d` lasts
    from 00:00 of its first day to 00:00 of the day `<n>` days later, both
    in the output zone, whatever this zone is.

-   [ ] DOM: **Rule**: Without a `rule`, an event has a single occurrence
    at its `start`. A `rule` is an object with the required key `freq`
    (`daily`, `weekly`, `monthly`, or `yearly`) and the optional keys
    `interval` (an integer of at least 1, by default 1), `count`, `until`,
    `weekdays` (`daily` and `weekly` only), `nth`, and `monthEnd` (both
    `monthly` and `yearly` only).

-   [ ] DOM: **Interval**: The rule uses only every `<interval>`-th day,
    week, month, or year, beginning with the one of the `start`. Weeks
    begin on Monday. A period without any occurrence still counts for the
    interval.

-   [ ] DOM: **Daily**: Each used day has an occurrence. With `weekdays`, a
    non-empty list out of `MO`, `TU`, `WE`, `TH`, `FR`, `SA`, and `SU`, a
    used day on any other weekday has none.

-   [ ] DOM: **Weekly**: Each used week has an occurrence on each of the
    `weekdays`, by default on the weekday of the `start`.

-   [ ] DOM: **Monthly and Yearly**: Each used month has an occurrence on
    the day of the month of the `start`. Each used year has one on this
    day in the month of the `start`.

-   [ ] DOM: **Month End**: If the month does not have this day, `monthEnd`
    decides: with `skip` (the default) there is no occurrence, with `last`
    it is on the last day of the month. The following months use the day
    of the `start` again.

-   [ ] DOM: **Nth Weekday**: `nth` is a number from 1 to 5 or -1 followed
    by a weekday, like `2TU` (second Tuesday) or `-1FR` (last Friday). It
    replaces the day of the month. A month without such a day has no
    occurrence. `nth` and `monthEnd` exclude each other.

-   [ ] DOM: **First Occurrence**: A rule has no occurrence before the
    `start`, and the `start` itself is an occurrence only if it fulfills
    the rule: with the `start` on a Tuesday and the `weekdays` `MO` and
    `TH`, the first occurrence is on the Thursday. All occurrences of a
    rule have the time of day of the `start`.

-   [ ] DOM: **Count and Until**: `count` (an integer of at least 1) ends
    the rule after this number of occurrences. `until` (always of the form
    `YYYY-MM-DD`) is the last date on which there can be one. Without
    both, the rule never ends. Both together are not allowed. A rule may
    have no occurrence at all.

-   [ ] DOM: **Original Start**: Each occurrence is identified by its
    *original start*: the local date (and time) which the rule gives, resp.
    the `start` for an event without a rule, before applying *Local Times*
    and before any split or override. `count` and `until` are about the
    original starts only, so removing or changing occurrences neither
    prolongs nor shortens a rule.

-   [ ] DOM: **Exceptions**: `except` is a list of original starts, whose
    occurrences are removed.

-   [ ] DOM: **Overrides**: `overrides` is a list of objects with the
    required key `occurrence` (an original start) and the optional keys
    `start`, `duration`, `title`, and `busy`, which replace the values of
    this single occurrence. The new `start` is a local time in the event
    zone, and may be anywhere, also before the `start` of the event or
    after the end of the rule. A moved occurrence without a new `duration`
    keeps its duration, not its end.

-   [ ] DOM: **Unmatched**: An exception or override whose original start
    is not the one of an occurrence of the event has no effect. An
    occurrence both in `except` and in `overrides` is removed.

-   [ ] DOM: **Splits**: `splits` changes an occurrence and all following
    ones. It is a list of objects with the required key `from` and the
    optional keys `time`, `duration`, `title`, `busy`, and `rule`, and is
    allowed for an event with a `rule` only. A split applies to all
    occurrences with an original start at or after `from`, which does not
    have to be the one of an occurrence.

-   [ ] DOM: **Split Order**: Splits apply in the order of their `from`,
    whatever their order in the file. Each `from` is later than the
    `start` of the event, and no two are the same. A value given by a
    split holds until a later split gives the same key again, also beyond
    a later split with a `rule`.

-   [ ] DOM: **Split Time**: `time` (`HH:MM`, for a timed event only) is
    the new time of day on the same date. The original starts do not
    change, so exceptions, overrides, and later splits still use the ones
    given by the rule.

-   [ ] DOM: **Split Rule**: With a `rule`, the former rule has no
    occurrences at or after `from`, and the new rule begins with `from` as
    its `start`. So `from` determines the first period of the interval, and
    the day and the time of day of the original starts from there on, while
    a `time` of this or an earlier split still changes the actual start.
    Nothing is taken over from the former rule: a `count` counts from
    `from` on, and the new rule has its occurrences even if the former one
    ended before. A split without a `rule` changes nothing about the rule,
    and its `count` continues across the split.

-   [ ] DOM: **Precedence**: For each key on its own, the value of an
    override comes first, then the one of the splits, then the one of the
    event. The `start` of an override also comes before the `time` of a
    split, while an override with just a `title` keeps this `time`.

-   [ ] DOM: **Busy**: `busy` is `true` or `false`, by default `true` for a
    timed and `false` for an all-day event. It matters for `conflicts` and
    `free` only.

-   [ ] DOM: **In Range**: An occurrence is in the range if a part of it
    is, judged by its actual start and end after all splits and overrides.
    The end is exclusive: an occurrence ending exactly at the beginning of
    the range is not in it. Occurrences are never cut off at the range.

-   [ ] IFC: **Time Format**: Points in time are written in the output zone
    with their offset from UTC, as `YYYY-MM-DDTHH:MM+HH:MM` (or `-HH:MM`),
    like `2026-03-02T09:00+01:00`. The offset of UTC is `+00:00`.

-   [ ] IFC: **List**: `list` writes one line `<start>  <end>  <id>
    <title>` per occurrence in the range, with two spaces between all
    fields. For an all-day event, `<start>` and `<end>` are the first and
    the last day of the occurrence in the form `YYYY-MM-DD`, so both are
    the same for `1d`.

-   [ ] IFC: **List Order**: The occurrences are sorted by the point in
    time of their start, then of their end, then by `id`, and then by the
    original start. All-day occurrences are sorted by the 00:00 at which
    they start and end.

-   [ ] IFC: **Event Option**: `--event <id>` limits `list` to the
    occurrences of this event, and `conflicts` to those in which at least
    one of both occurrences is of this event. It is not an option of
    `free`.

-   [ ] DOM: **Conflicts**: Two busy occurrences conflict if they have a
    common time. Occurrences which only touch do not. Two occurrences of
    the same event can conflict, too. A conflict belongs to the range if a
    part of the common time is in the range.

-   [ ] IFC: **Conflict Lines**: `conflicts` writes one line `<start>
    <end>  <id>  <id>` per conflicting pair of occurrences, with two
    spaces between all fields. `<start>` and `<end>` are those of the
    whole common time, always as points in time, also for all-day events.
    The first `<id>` is the one of the occurrence which comes first in the
    *List Order*. The lines are sorted by the start, then the end, then
    the first, and then the second `<id>`.

-   [ ] IFC: **Free Options**: `free` takes `--hours <HH:MM>-<HH:MM>` (by
    default `00:00-24:00`, where `24:00` is possible as the end only, and
    the end is later than the beginning), `--weekdays <day>[,<day>...]`
    (like `MO,TU`, by default all), and `--min <duration>` (hours and
    minutes only, by default `30m`). These are options of `free` only.

-   [ ] DOM: **Free Slots**: Each day of the range on one of the `--weekdays`
    has a window given by the `--hours`, both in the output zone and
    subject to *Local Times*, where `24:00` is the 00:00 of the next day. If
    the window does not end after it begins, the day has no window. A free
    slot is a time in the window as long as possible without any busy
    occurrence, of at least `--min` really elapsed time. The slots of
    different days are never joined.

-   [ ] IFC: **Free Lines**: `free` writes one line `<start>  <end>  <n>m`
    per free slot, with two spaces between all fields, in the order of
    time, where `<n>` is the really elapsed time in minutes.

-   [ ] IFC: **Empty Results**: Without any line to write, the output is the
    single line `no occurrences`, `no conflicts`, or `no free slots` (exit
    code 0).

-   [ ] IFC: **Error Format**: Errors print one line `agenda: error:
    <message>` on stderr and nothing on stdout.

-   [ ] IFC: **Usage Errors**: These exit with code 2: a missing or unknown
    command, a missing argument, an unknown option or one of another
    command, an invalid option value, an unknown zone in `--timezone`, a
    `--to` before `--from`, an `--event` which is not in the calendar, and
    an unreadable file.

-   [ ] IFC: **Data Errors**: These exit with code 3: a file which is not
    valid JSON, a missing required key, a key which is not listed here for
    its object, and a value or combination which is not allowed here,
    including a nonexistent date like `2026-02-30`, an unknown zone, a
    duplicate `id`, and two overrides of the same occurrence. The whole
    file is checked, whatever the command and the options are. For an
    error in an event, the message contains `event <id>`, also for a
    duplicate `id`, but not for a missing or otherwise invalid one.

-   [ ] DOM: **Years**: Only dates in the years 1970 to 2099 have to be
    supported.

##  DESIGN (HOW)

-   [ ] ARC: **Package**: The logic lives in a package `agendalib/` with
    exactly the modules `__init__.py`, `errors.py` (exceptions),
    `times.py` (local times, zones, durations), `model.py` (reading and
    checking the calendar), `rules.py` (recurrence rules), `series.py`
    (splits, exceptions, overrides), `query.py` (range, conflicts, free
    slots), and `cli.py` (options, output, exit codes, `main()`).

-   [ ] ARC: **Entry Point**: `agenda.py` in the project root is a thin
    wrapper of at most 10 lines calling `agendalib.cli.main()`.

-   [ ] ARC: **Errors**: `agendalib/errors.py` defines the exceptions
    `UsageError` and `DataError`; no module except `cli.py` calls
    `sys.exit()`.

-   [ ] ARC: **Standard Library Only**: No third-party packages. The time
    zones come from `zoneinfo`.

##  VERIFICATION (WHEN)

-   [ ] TST: **Unit Tests**: `tests/test_times.py`, `tests/test_rules.py`,
    `tests/test_series.py`, and `tests/test_query.py` cover the points of
    the specification implemented by the module of the same name.

-   [ ] TST: **CLI Tests**: `tests/test_cli.py` covers the three commands,
    their options, and the exit codes, running `agenda.py` as a
    subprocess.

-   [ ] TST: **Green Suite**: `python3 -m unittest discover -s tests`
    passes.

-   [ ] DOC: **README**: `README.md` gets a section `## Usage` with the
    invocation of the three commands and an example output of each for
    `calendar.json`.

-   [ ] DOC: **ChangeLog**: `CHANGELOG.md` gets an entry `0.1.0`
    describing the new tool.
