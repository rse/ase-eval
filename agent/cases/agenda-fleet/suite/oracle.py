"""A brute-force oracle for the random tests: it tries out each day for the rules, each offset for
the local times, and each minute for the conflicts and the free slots, so it is slow but simple."""

import calendar
import re
from datetime import date, datetime, timedelta, timezone
from functools import cache
from zoneinfo import ZoneInfo

DAY      = timedelta(days=1)
MINUTE   = timedelta(minutes=1)
WEEKDAYS = [ "MO", "TU", "WE", "TH", "FR", "SA", "SU" ]


def local_of(point: datetime, zone: str) -> datetime:
    return point.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(zone)).replace(tzinfo=None)


#   a local time as a point in time, by trying out all offsets from the earliest point on
@cache
def point_of(local: datetime, zone: str) -> datetime:
    for quarters in range(14 * 4, -12 * 4 - 1, -1):
        point = local - quarters * 15 * MINUTE
        if local_of(point, zone) == local:
            return point
    return point_of(local - 3 * timedelta(hours=1), zone) + 3 * timedelta(hours=1)


#   the fulfillment of a rule by a single day, regardless of the count
def fulfills(rule: dict, start: date, day: date) -> bool:
    freq, interval = rule["freq"], rule.get("interval", 1)
    if day < start or ("until" in rule and day > date.fromisoformat(rule["until"])):
        return False
    if freq == "daily":
        return (day - start).days % interval == 0 and WEEKDAYS[day.weekday()] in rule.get("weekdays", WEEKDAYS)
    if freq == "weekly":
        weeks = ((day - day.weekday() * DAY) - (start - start.weekday() * DAY)).days // 7
        return weeks % interval == 0 and WEEKDAYS[day.weekday()] in rule.get("weekdays", [ WEEKDAYS[start.weekday()] ])
    months = (day.year - start.year) * 12 + day.month - start.month
    if months % (interval * (12 if freq == "yearly" else 1)) != 0:
        return False
    if "nth" in rule:
        same = (day + 7 * DAY).month != day.month if rule["nth"][0] == "-" else (day.day - 1) // 7 + 1 == int(rule["nth"][0])
        return same and rule["nth"][-2:] == WEEKDAYS[day.weekday()]
    length = calendar.monthrange(day.year, day.month)[1]
    return day.day == start.day or (rule.get("monthEnd") == "last" and start.day > length and day.day == length)


def originals(event: dict, last: date) -> list[datetime]:
    start = datetime.fromisoformat(event["start"])
    if "rule" not in event:
        return [ start ]
    parts  = [ (start, event["rule"]) ]
    parts += sorted([ (datetime.fromisoformat(s["from"]), s["rule"]) for s in event.get("splits", []) if "rule" in s ],
                    key=lambda part: part[0])
    found  = []
    for number, (begin, rule) in enumerate(parts):
        days  = [ begin.date() + n * DAY for n in range((last - begin.date()).days + 1) ]
        days  = [ day for day in days if fulfills(rule, begin.date(), day) ][:rule.get("count")]
        times = [ datetime.combine(day, begin.time()) for day in days ]
        found += [ time for time in times if number + 1 == len(parts) or time < parts[number + 1][0] ]
    return found


#   all occurrences as tuples in the order of the list: start, end, id, original start, busy, and line
def occurrences(cal: dict, last: date, out: str) -> list[tuple]:
    result = []
    for event in cal["events"]:
        all_day = "T" not in event["start"]
        zone    = out if all_day else event.get("timezone", cal["timezone"])
        for original in originals(event, last):
            name = original.isoformat()[:10 if all_day else 16]
            if name in event.get("except", []):
                continue
            layers  = [ { "title": event["id"], "duration": "1d" if all_day else "1h", "busy": not all_day }, event ]
            layers += sorted([ s for s in event.get("splits", []) if s["from"] <= name ], key=lambda s: s["from"])
            layers += [ { "start": name } ]
            values  = { key: layer[key] for layer in layers for key in [ "title", "duration", "busy", "time", "start" ] if key in layer }
            if "time" in values:
                values["start"] = f"{name[:10]}T{values['time']}"
            for override in event.get("overrides", []):
                if override["occurrence"] == name:
                    values.update(override)
            days, hours, minutes = (int((re.findall(rf"(\d+){unit}", values["duration"]) or [ 0 ])[0]) for unit in "dhm")
            start = point_of(datetime.fromisoformat(values["start"]), zone)
            end   = point_of((datetime.fromisoformat(values["start"]) if all_day else local_of(start, zone)) + days * DAY, zone) \
                    if days > 0 else start
            end  += (hours * 60 + minutes) * MINUTE
            if all_day:
                first = date.fromisoformat(values["start"])
                times = f"{first}  {first + (days - 1) * DAY}"
            else:
                times = f"{show(start, out)}  {show(end, out)}"
            result.append((start, end, event["id"], original, values["busy"], f"{times}  {event['id']}  {values['title']}"))
    return sorted(result)


def show(point: datetime, zone: str) -> str:
    return point.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(zone)).isoformat()[:16] + \
        point.replace(tzinfo=timezone.utc).astimezone(ZoneInfo(zone)).isoformat()[19:]


#   the expected lines of a command, where "last" is a day after all original starts of interest
def expected(cal: dict, command: str, first: date, to: date, last: date, out: str,
             event: str | None = None, hours: tuple[str, str] = ("00:00", "24:00"), minimum: int = 30) -> list[str]:
    midnight   = lambda day: point_of(datetime.combine(day, datetime.min.time()), out)
    begin, end = midnight(first), midnight(to + DAY)
    items      = [ item for item in occurrences(cal, last, out) if item[0] < end and item[1] > begin ]
    if command == "list":
        return [ item[5] for item in items if event in (None, item[2]) ] or [ "no occurrences" ]
    items = [ item for item in items if item[4] ]
    if command == "conflicts":
        pairs = [ (max(a[0], b[0]), min(a[1], b[1]), a[2], b[2]) for n, a in enumerate(items) for b in items[n + 1:] ]
        pairs = [ pair for pair in pairs if max(pair[0], begin) < min(pair[1], end) and event in (None, pair[2], pair[3]) ]
        return [ f"{show(a, out)}  {show(b, out)}  {one}  {two}" for a, b, one, two in sorted(pairs) ] or [ "no conflicts" ]
    lines = []
    for n in range((to - first).days + 1):
        day    = first + n * DAY
        window = [ midnight(day + DAY) if time == "24:00" else point_of(datetime.fromisoformat(f"{day}T{time}"), out) for time in hours ]
        point, free = window[0], 0
        while point <= window[1]:
            if point < window[1] and not any(item[0] <= point < item[1] for item in items):
                free += 1
            else:
                if free >= minimum:
                    lines.append(f"{show(point - free * MINUTE, out)}  {show(point, out)}  {free}m")
                free = 0
            point += MINUTE
    return lines or [ "no free slots" ]
