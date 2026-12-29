# Agenda

I keep my appointments in `calendar.json`, and I would like to ask it on
the command line what is going on, what collides, and when I am free.

## Usage

```
$ python3 agenda.py list calendar.json --from 2026-03-02 --to 2026-03-11
2026-03-02T09:00+01:00  2026-03-02T09:30+01:00  standup  Team Standup
2026-03-04T09:00+01:00  2026-03-04T09:30+01:00  standup  Team Standup
2026-03-04T09:00+01:00  2026-03-04T10:00+01:00  review  Review with New York
2026-03-09T09:00+01:00  2026-03-09T09:30+01:00  standup  Team Standup
2026-03-10  2026-03-11  fair  Trade Fair

$ python3 agenda.py conflicts calendar.json --from 2026-03-02 --to 2026-03-11
2026-03-04T09:00+01:00  2026-03-04T09:30+01:00  standup  review

$ python3 agenda.py free calendar.json --from 2026-03-02 --to 2026-03-04 --hours 09:00-17:00
2026-03-02T09:30+01:00  2026-03-02T17:00+01:00  450m
2026-03-03T09:00+01:00  2026-03-03T17:00+01:00  480m
2026-03-04T10:00+01:00  2026-03-04T17:00+01:00  420m
```
