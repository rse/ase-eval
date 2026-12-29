"""Hidden suite of the case "agenda": random calendars with fixed seeds around the days on which
the clocks change, whose results are compared with the ones of a brute-force oracle."""

import random
import unittest
from datetime import date, timedelta

import oracle
from agenda_base import BERLIN, Case, run

ZONES = [ BERLIN, "America/New_York", "Asia/Tokyo", "UTC" ]


#   a random event, which begins up to 80 days before the middle of the range
def random_event(rnd: random.Random, name: str, middle: date) -> dict:
    all_day = rnd.random() < 0.2
    first   = middle - timedelta(days=rnd.randrange(80))
    clock   = lambda: f"{rnd.choice([ 0, 1, 2, 2, 3, 9, 12, 18, 23 ]):02}:{rnd.choice([ 0, 15, 30 ]):02}"
    stamp   = lambda day, time: day.isoformat() if all_day else f"{day}T{time}"
    length  = lambda: rnd.choice([ "1d", "2d" ] if all_day else [ "45m", "5h", "1d", "1d", "24h", "1d3h", "2d1h" ])

    def rule(day: date) -> dict:
        freq   = rnd.choice([ "daily" ] * 5 + [ "weekly" ] * 3 + [ "monthly", "yearly" ])
        result = { "freq": freq, "interval": rnd.choice([ 1, 1, 2, 3 ]) }
        if freq in ("daily", "weekly") and rnd.random() < 0.5:
            result["weekdays"] = rnd.sample(oracle.WEEKDAYS, rnd.randint(2, 5))
        elif freq in ("monthly", "yearly") and rnd.random() < 0.8:
            result |= rnd.choice([ { "monthEnd": "last" }, { "nth": rnd.choice([ "1", "4", "5", "-1" ]) + rnd.choice(oracle.WEEKDAYS) } ])
        limit = rnd.random()
        if limit < 0.4:
            result["count"] = rnd.randint(1, 60)
        elif limit < 0.6:
            result["until"] = (day + timedelta(days=rnd.randrange(90))).isoformat()
        return result

    time   = clock()
    event  = { "id": name, "start": stamp(first, time), "duration": length() }
    if not all_day and rnd.random() < 0.5:
        event["timezone"] = rnd.choice(ZONES)
    if all_day and rnd.random() < 0.5:
        event["busy"] = True
    if rnd.random() < 0.1:
        return event
    event["rule"] = rule(first)
    splits = []
    for day in rnd.sample(range(1, 80), rnd.randrange(3)):
        split = { "from": stamp(first + timedelta(days=day), rnd.choice([ time, clock() ])), "title": f"split {day}" }
        if not all_day and rnd.random() < 0.5:
            split["time"] = clock()
        if rnd.random() < 0.4:
            split["duration"] = length()
        if rnd.random() < 0.4:
            split["rule"] = rule(first + timedelta(days=day))
        splits.append(split)
    event["splits"] = splits
    last    = middle + timedelta(days=60)
    known   = [ stamp(o.date(), o.isoformat()[11:16]) for o in oracle.originals(event, last) ]
    near    = [ o for o in known if abs((date.fromisoformat(o[:10]) - middle).days) < 6 ]
    known   = known + near * 5 + [ stamp(middle, clock()) ]
    event["except"]    = rnd.sample(known, min(len(known), 2))
    event["overrides"] = []
    for original in sorted(set(rnd.sample(known, min(len(known), 5)))):
        override = { "occurrence": original }
        if rnd.random() < 0.7:
            override["start"] = stamp(middle + timedelta(days=rnd.randint(-5, 5)), clock())
        if rnd.random() < 0.3:
            override["duration"] = length()
        if rnd.random() < 0.3:
            override["title"] = "moved"
        if rnd.random() < 0.2:
            override["busy"] = rnd.random() < 0.5
        event["overrides"].append(override)
    return event


class TestRandom(Case):

    def compare(self, command: str, seeds: range) -> None:
        for seed in seeds:
            rnd    = random.Random(f"{command}-{seed}")
            middle = rnd.choice([ date(2026, 3, 29), date(2026, 3, 8), date(2026, 10, 25), date(2026, 11, 1), date(2024, 2, 29) ])
            cal    = { "timezone": rnd.choice(ZONES), "events": [ random_event(rnd, name, middle) for name in "abcde"[:rnd.randint(3, 5)] ] }
            first  = middle - timedelta(days=rnd.randrange(4))
            to     = middle + timedelta(days=rnd.randrange(4))
            out    = rnd.choice(ZONES)
            args   = [ "--from", first.isoformat(), "--to", to.isoformat(), "--timezone", out ]
            extra  = {}
            if command == "free":
                extra = { "hours": rnd.choice([ ("00:00", "24:00"), ("02:30", "12:00"), ("01:00", "23:30") ]), "minimum": rnd.choice([ 1, 30, 100 ]) }
                args += [ "--hours", "-".join(extra["hours"]), "--min", f"{extra['minimum']}m" ]
            elif rnd.random() < 0.3:
                extra = { "event": "a" }
                args += [ "--event", "a" ]
            result = run(cal, command, *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.splitlines(), oracle.expected(cal, command, first, to, middle + timedelta(days=60), out, **extra),
                             f"seed {seed}: {command} {' '.join(args)}: {cal}")

    def test_random_list(self) -> None:
        self.compare("list", range(40))

    def test_random_conflicts(self) -> None:
        self.compare("conflicts", range(30))

    def test_random_free(self) -> None:
        self.compare("free", range(20))


if __name__ == "__main__":
    unittest.main()
