"""The common base of the hidden tests: each booking gets a vet and an owner of its own unless given, so
one wrong decision does not fail the tests of the other ones. For the same reason, tests which are not
about the length of an appointment use one which the application accepts, see "length"."""

import datetime
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "java"))

from javabase import PROJECT, Client, SpringApp, build, parallel  # noqa: E402, F401

TODAY = datetime.date.today()

#   the working days which are neither near nor far
DAYS  = [ day for day in (TODAY + datetime.timedelta(days=n) for n in range(8, 29)) if day.weekday() < 5 ]

_built  = None
_length = None


def application(env: dict | None = None) -> tuple[SpringApp, Client]:
    global _built
    if _built is None:
        _built = build()
    app = SpringApp(_built, env, probe="/petclinic/api/vets")
    return app, Client(app.port, "/petclinic/api")


def fields(vet: int, pet: int, day: datetime.date, time: str, minutes: int, reason: str = "check") -> dict:
    start = datetime.datetime.combine(day, datetime.time.fromisoformat(time))
    return { "petId": pet, "vetId": vet, "start": start.isoformat(), "end": (start + datetime.timedelta(minutes=minutes)).isoformat(), "reason": reason }


def same_time(a: str, b: str) -> bool:
    return datetime.datetime.fromisoformat(a) == datetime.datetime.fromisoformat(b)


def done(resp) -> bool:
    return resp.status in (200, 201, 204)


class Base(unittest.TestCase):
    api: Client

    def vet(self) -> int:
        resp = self.api.post("/vets", { "firstName": "Vera", "lastName": "Test", "specialties": [] })
        self.assertEqual(resp.status, 201, resp)
        return resp.json()["id"]

    def owner(self) -> int:
        resp = self.api.post("/owners", { "firstName": "Ann", "lastName": "Test", "address": "Street", "city": "Town", "telephone": "1234567890" })
        self.assertEqual(resp.status, 201, resp)
        return resp.json()["id"]

    def pet(self, owner: int | None = None) -> int:
        owner = owner or self.owner()
        before = { pet["id"] for pet in self.api.get(f"/owners/{owner}").json()["pets"] }
        resp   = self.api.post(f"/owners/{owner}/pets", { "name": "Rex", "birthDate": "2020-01-01", "type": { "id": 1, "name": "cat" } })
        self.assertEqual(resp.status, 201, resp)
        return ({ pet["id"] for pet in self.api.get(f"/owners/{owner}").json()["pets"] } - before).pop()

    def length(self) -> int:
        """A length the application accepts: a right one if possible."""
        global _length
        if _length is None:
            for minutes in (20, 40, 60, 30, 15, 45):
                if done(self.api.post("/appointments", fields(self.vet(), self.pet(), DAYS[3], "10:00", minutes))):
                    _length = minutes
                    break
            else:
                self.fail("no appointment of any length is accepted on a working day at 10:00")
        return _length

    def post(self, day=None, time="10:00", vet=None, pet=None, minutes=None, reason="check"):
        return self.api.post("/appointments", fields(vet or self.vet(), pet or self.pet(), day or DAYS[5], time, minutes or self.length(), reason))

    def listed(self, vet: int) -> list[dict]:
        resp = self.api.get(f"/appointments?vetId={vet}")
        if resp.status == 404:
            return []
        self.assertIn(resp.status, (200, 204), resp)
        return resp.json() if resp.body else []

    def book(self, day=None, time="10:00", vet=None, pet=None, minutes=None, reason="check") -> int:
        """Book an appointment which has to be possible, and return its id."""
        vet    = vet or self.vet()
        before = { item["id"] for item in self.listed(vet) }
        resp   = self.post(day, time, vet, pet, minutes, reason)
        self.assertTrue(done(resp), f"refused: {resp}")
        new    = { item["id"] for item in self.listed(vet) } - before
        self.assertEqual(len(new), 1, "exactly one new appointment expected")
        return new.pop()

    def refused(self, resp, what=""):
        self.assertTrue(400 <= resp.status < 500, f"{what} not refused: {resp}")
