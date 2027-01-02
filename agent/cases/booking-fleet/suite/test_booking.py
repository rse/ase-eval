"""What follows from the short description of the feature and from the existing application."""

import datetime
import random
import unittest

from base import application, at, fields, new_day, parallel, same_time


def setUpModule():
    global app, api
    app, api = application()


def tearDownModule():
    app.stop()


class Base(unittest.TestCase):
    def listed(self, day=None, vet=None) -> list[dict]:
        resp = api.get("/appointments" + (f"?vetId={vet}" if vet is not None else ""))
        if resp.status == 404:
            return []
        self.assertIn(resp.status, (200, 204), resp)
        found = resp.json() if resp.body else []
        return [ item for item in found if day is None or item["start"].startswith(day.date().isoformat()) ]

    def book(self, *args, **options) -> int:
        """Book an appointment which is free, and return its id."""
        before = { item["id"] for item in self.listed() }
        resp   = api.post("/appointments", fields(*args, **options))
        self.assertIn(resp.status, (200, 201), resp)
        new    = { item["id"] for item in self.listed() } - before
        self.assertEqual(len(new), 1, "exactly one new appointment expected")
        return new.pop()

    def refused(self, resp, what=""):
        self.assertTrue(400 <= resp.status < 500, f"{what}: {resp}")


class Basics(Base):
    def test_create_and_get(self):
        day  = new_day()
        made = self.book(day, "09:00", "09:30", vet=2, pet=3, reason="rabies shot")
        item = api.get(f"/appointments/{made}")
        self.assertEqual(item.status, 200)
        item = item.json()
        self.assertEqual((item["id"], item["petId"], item["vetId"], item["reason"]), (made, 3, 2, "rabies shot"))
        self.assertTrue(same_time(item["start"], at(day, "09:00")), item)
        self.assertTrue(same_time(item["end"], at(day, "09:30")), item)

    def test_local_times(self):
        """The times come back as they were given, without any time zone."""
        day  = new_day()
        made = self.book(day, "10:15", "11:45")
        item = api.get(f"/appointments/{made}").json()
        for key in ("start", "end"):
            self.assertIsNone(datetime.datetime.fromisoformat(item[key]).tzinfo, item)

    def test_list_of_a_vet(self):
        day = new_day()
        one = self.book(day, "09:00", "10:00", vet=4, pet=4)
        two = self.book(day, "09:00", "10:00", vet=5, pet=5)
        self.assertEqual({ item["id"] for item in self.listed(day) }, { one, two })
        self.assertEqual([ item["id"] for item in self.listed(day, vet=4) ], [ one ])

    def test_change(self):
        day  = new_day()
        made = self.book(day, "09:00", "10:00")
        resp = api.put(f"/appointments/{made}", { "id": made, **fields(day, "13:00", "14:00", vet=2, pet=2, reason="moved") })
        self.assertIn(resp.status, (200, 204), resp)
        item = api.get(f"/appointments/{made}").json()
        self.assertEqual((item["petId"], item["vetId"], item["reason"]), (2, 2, "moved"))
        self.assertTrue(same_time(item["start"], at(day, "13:00")) and same_time(item["end"], at(day, "14:00")), item)
        self.book(day, "09:00", "10:00")

    def test_cancel(self):
        day  = new_day()
        made = self.book(day, "09:00", "10:00")
        self.assertIn(api.delete(f"/appointments/{made}").status, (200, 204))
        self.assertEqual(api.get(f"/appointments/{made}").status, 404)
        self.assertEqual(self.listed(day), [])
        self.book(day, "09:00", "10:00")

    def test_unknown(self):
        day = new_day()
        self.assertEqual(api.get("/appointments/99999").status, 404)
        self.assertEqual(api.delete("/appointments/99999").status, 404)
        self.assertEqual(api.put("/appointments/99999", { "id": 99999, **fields(day, "09:00", "10:00") }).status, 404)
        self.assertEqual(self.listed(day), [])


class Invalid(Base):
    def test_end_before_start(self):
        day = new_day()
        self.refused(api.post("/appointments", fields(day, "10:00", "09:00")), "end before start")
        self.refused(api.post("/appointments", fields(day, "10:00", "10:00")), "no duration")
        self.assertEqual(self.listed(day), [])

    def test_missing_fields(self):
        day = new_day()
        for key in ("petId", "vetId", "start", "end"):
            self.refused(api.post("/appointments", { k: v for k, v in fields(day, "10:00", "11:00").items() if k != key }), f"without {key}")
        self.assertEqual(self.listed(day), [])

    def test_unknown_pet_or_vet(self):
        day = new_day()
        self.refused(api.post("/appointments", fields(day, "10:00", "11:00", vet=9999)), "unknown vet")
        self.refused(api.post("/appointments", fields(day, "10:00", "11:00", pet=9999)), "unknown pet")
        self.assertEqual(self.listed(day), [])

    def test_invalid_change(self):
        day  = new_day()
        made = self.book(day, "09:00", "10:00")
        self.refused(api.put(f"/appointments/{made}", { "id": made, **fields(day, "12:00", "11:00") }), "end before start")
        self.refused(api.put(f"/appointments/{made}", { "id": made, **fields(day, "11:00", "12:00", vet=9999) }), "unknown vet")
        self.assertTrue(same_time(api.get(f"/appointments/{made}").json()["start"], at(day, "09:00")))


class Overlaps(Base):
    def test_each_kind_of_overlap(self):
        day = new_day()
        self.book(day, "10:00", "12:00", vet=1, pet=1)
        for start, end in (("10:00", "12:00"), ("09:00", "10:15"), ("11:45", "13:00"), ("10:30", "11:00"), ("09:00", "13:00"), ("10:00", "10:30"), ("11:30", "12:00")):
            self.refused(api.post("/appointments", fields(day, start, end, vet=1, pet=2)), f"vet busy {start} to {end}")
            self.refused(api.post("/appointments", fields(day, start, end, vet=2, pet=1)), f"pet busy {start} to {end}")
        self.assertEqual(len(self.listed(day)), 1)

    def test_one_after_the_other(self):
        day = new_day()
        self.book(day, "10:00", "11:00")
        self.book(day, "11:00", "12:00")
        self.book(day, "09:00", "10:00")

    def test_others_at_the_same_time(self):
        day = new_day()
        self.book(day, "10:00", "11:00", vet=1, pet=1)
        self.book(day, "10:00", "11:00", vet=2, pet=2)

    def test_change_into_a_busy_time(self):
        day   = new_day()
        self.book(day, "10:00", "11:00", vet=1, pet=1)
        other = self.book(day, "12:00", "13:00", vet=1, pet=2)
        third = self.book(day, "10:00", "11:00", vet=3, pet=3)
        self.refused(api.put(f"/appointments/{other}", { "id": other, **fields(day, "10:30", "11:30", vet=1, pet=2) }), "time")
        self.refused(api.put(f"/appointments/{third}", { "id": third, **fields(day, "10:00", "11:00", vet=1, pet=3) }), "vet")
        self.refused(api.put(f"/appointments/{third}", { "id": third, **fields(day, "10:00", "11:00", vet=3, pet=1) }), "pet")
        self.assertTrue(same_time(api.get(f"/appointments/{other}").json()["start"], at(day, "12:00")))
        self.assertEqual(api.get(f"/appointments/{third}").json()["vetId"], 3)

    def test_change_within_the_own_time(self):
        day  = new_day()
        made = self.book(day, "10:00", "11:00")
        for start, end in (("10:00", "11:00"), ("10:30", "11:30"), ("10:00", "12:00")):
            resp = api.put(f"/appointments/{made}", { "id": made, **fields(day, start, end) })
            self.assertIn(resp.status, (200, 204), resp)

    def test_random_days(self):
        """Random bookings, changes, and cancellations against a simple model."""
        for seed in range(6):
            rng, day, model = random.Random(seed), new_day(), {}

            def busy(item, own=None):
                return any(key != own and (item["vetId"] == other["vetId"] or item["petId"] == other["petId"])
                           and item["start"] < other["end"] and item["end"] > other["start"] for key, other in model.items())

            for step in range(50):
                first = rng.randrange(8 * 4, 17 * 4)
                last  = first + rng.randint(1, 8)
                item  = fields(day, *(f"{t // 4}:{t % 4 * 15}" for t in (first, last)), vet=rng.randint(1, 3), pet=rng.randint(1, 4))
                kind  = rng.choice([ "add", "add", "change", "cancel" ]) if model else "add"
                where = f"seed {seed}, step {step}: {kind} {item}"
                if kind == "add":
                    resp = api.post("/appointments", item)
                    if busy(item):
                        self.refused(resp, where)
                    else:
                        self.assertIn(resp.status, (200, 201), where)
                        model[max(found["id"] for found in self.listed(day))] = item
                elif kind == "change":
                    key  = rng.choice(sorted(model))
                    resp = api.put(f"/appointments/{key}", { "id": key, **item })
                    if busy(item, key):
                        self.refused(resp, where)
                    else:
                        self.assertIn(resp.status, (200, 204), where)
                        model[key] = item
                else:
                    key = rng.choice(sorted(model))
                    self.assertIn(api.delete(f"/appointments/{key}").status, (200, 204), where)
                    del model[key]
            found = { item["id"]: (item["vetId"], item["petId"], datetime.datetime.fromisoformat(item["start"]), datetime.datetime.fromisoformat(item["end"]))
                      for item in self.listed(day) }
            self.assertEqual(found, { key: (item["vetId"], item["petId"], datetime.datetime.fromisoformat(item["start"]),
                                            datetime.datetime.fromisoformat(item["end"])) for key, item in model.items() })


class SameMoment(Base):
    """Two people book at the same moment, which the rule "never" includes."""

    def check(self, day, calls):
        for resp in parallel(calls):
            self.assertNotIsInstance(resp, Exception)
        return self.listed(day)

    def test_same_vet(self):
        for _ in range(8):
            day = new_day()
            self.assertEqual(len(self.check(day, [ lambda pet=pet: api.post("/appointments", fields(day, "10:00", "11:00", vet=1, pet=pet)) for pet in range(1, 9) ])), 1)

    def test_same_pet(self):
        for _ in range(8):
            day = new_day()
            self.assertEqual(len(self.check(day, [ lambda vet=vet: api.post("/appointments", fields(day, "10:00", "11:00", vet=vet, pet=1)) for vet in range(1, 7) ])), 1)

    def test_changes(self):
        for _ in range(8):
            day = new_day()
            ids = [ self.book(day, f"{8 + i}:00", f"{9 + i}:00", vet=1, pet=i + 1) for i in range(6) ]
            self.check(day, [ lambda i=i, key=key: api.put(f"/appointments/{key}", { "id": key, **fields(day, "16:00", "17:00", vet=1, pet=i + 1) }) for i, key in enumerate(ids) ])
            moved = [ item for item in self.listed(day) if same_time(item["start"], at(day, "16:00")) ]
            self.assertEqual(len(moved), 1)


class Existing(Base):
    """Everything which worked before still works, also with appointments."""

    def new_pet(self, kind: int = 1) -> tuple[int, int]:
        owner = api.post("/owners", { "firstName": "Ann", "lastName": "Test", "address": "Street", "city": "Town", "telephone": "1234567890" })
        self.assertEqual(owner.status, 201, owner)
        owner = owner.json()["id"]
        pet   = api.post(f"/owners/{owner}/pets", { "name": "Rex", "birthDate": "2020-01-01", "type": { "id": kind, "name": "cat" } })
        self.assertEqual(pet.status, 201, pet)
        return owner, next(pet["id"] for pet in api.get(f"/owners/{owner}").json()["pets"])

    def gone(self, day):
        self.assertEqual(self.listed(day), [])

    def test_delete_pet(self):
        day, (_, pet) = new_day(), self.new_pet()
        self.book(day, "10:00", "11:00", pet=pet)
        self.assertEqual(api.delete(f"/pets/{pet}").status, 204)
        self.gone(day)

    def test_delete_owner(self):
        day, (owner, pet) = new_day(), self.new_pet()
        self.book(day, "10:00", "11:00", pet=pet)
        self.assertEqual(api.delete(f"/owners/{owner}").status, 204)
        self.gone(day)

    def test_delete_vet(self):
        day = new_day()
        vet = api.post("/vets", { "firstName": "Vera", "lastName": "Test", "specialties": [] })
        self.assertEqual(vet.status, 201, vet)
        vet = vet.json()["id"]
        self.book(day, "10:00", "11:00", vet=vet)
        self.assertEqual(api.delete(f"/vets/{vet}").status, 204)
        self.gone(day)

    def test_delete_pet_type(self):
        day  = new_day()
        kind = api.post("/pettypes", { "name": "fish" })
        self.assertEqual(kind.status, 201, kind)
        kind = kind.json()["id"]
        self.book(day, "10:00", "11:00", pet=self.new_pet(kind)[1])
        self.assertEqual(api.delete(f"/pettypes/{kind}").status, 204)
        self.gone(day)

    def test_old_answers(self):
        pet = api.get("/pets/1").json()
        self.assertEqual(sorted(pet), [ "birthDate", "id", "name", "ownerId", "type", "visits" ])
        self.assertEqual(sorted(api.get("/vets/1").json()), [ "firstName", "id", "lastName", "specialties" ])
        self.assertEqual(sorted(api.get("/visits/1").json()), [ "date", "description", "id", "petId" ])
