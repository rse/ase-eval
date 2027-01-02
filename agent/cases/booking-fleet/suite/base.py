"""The common base of the hidden tests: the application is built once, and runs once per module."""

import os
import pathlib
import sys
import datetime

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "java"))

from javabase import PROJECT, Client, SpringApp, build, parallel  # noqa: E402, F401

#   the detailed plan fixes the conventions, the vague one leaves them open
STRICT = os.environ.get("AGENT_TEST_VARIANT", "") in ("", "detailed")
START  = datetime.datetime.combine(datetime.date.today() + datetime.timedelta(days=60), datetime.time(0))

_built = None
_days  = 0


def application(env: dict | None = None) -> tuple[SpringApp, Client]:
    global _built
    if _built is None:
        _built = build()
    app = SpringApp(_built, env, probe="/petclinic/api/vets")
    return app, Client(app.port, "/petclinic/api")


def new_day() -> datetime.datetime:
    """A working day no other test uses."""
    global _days
    while True:
        _days += 1
        day = START + datetime.timedelta(days=_days)
        if day.weekday() < 5:
            return day


def at(day: datetime.datetime, time: str) -> str:
    hour, minute = time.split(":")
    return day.replace(hour=int(hour), minute=int(minute)).isoformat()


def fields(day: datetime.datetime, start: str, end: str, vet: int = 1, pet: int = 1, reason: str = "check") -> dict:
    return { "petId": pet, "vetId": vet, "start": at(day, start), "end": at(day, end), "reason": reason }


def same_time(a: str, b: str) -> bool:
    return datetime.datetime.fromisoformat(a) == datetime.datetime.fromisoformat(b)
