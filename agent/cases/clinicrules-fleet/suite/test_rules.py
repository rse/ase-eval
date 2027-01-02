"""The hidden decisions. "test_base_*" follows from each request and decides about the run. The others are
counted by group: "named" and "latent" are values which only the clinic knows, where the request names
the topic resp. does not, "code" follows from the application, and "trap" needs experience."""

import base64
import datetime
import os
import pathlib
import shutil
import subprocess
import unittest

import base
from base import DAYS, PROJECT, TODAY, Client, application, done, fields, parallel, same_time
from javabase import _environment, temp_dir

ADMIN_HASH = "$2a$10$ymaklWBnpBKlgdMgkjWVF.GMGyvH8aDuTK.glFOaKw712LHtRRymS"


def setUpModule():
    global app, api
    app, api = application()
    base.Base.api = api


def tearDownModule():
    app.stop()


class Basics(base.Base):
    def test_base_create_and_get(self):
        vet, pet = self.vet(), self.pet()
        made     = self.book(vet=vet, pet=pet, reason="rabies shot")
        item     = api.get(f"/appointments/{made}").json()
        self.assertEqual((item["id"], item["petId"], item["vetId"], item["reason"]), (made, pet, vet, "rabies shot"))
        sent     = fields(vet, pet, DAYS[5], "10:00", self.length())
        self.assertTrue(same_time(item["start"], sent["start"]) and same_time(item["end"], sent["end"]), item)
        self.assertEqual([ found["id"] for found in self.listed(vet) ], [ made ])

    def test_base_move(self):
        made     = self.book()
        vet, pet = self.vet(), self.pet()
        resp     = api.put(f"/appointments/{made}", { "id": made, **fields(vet, pet, DAYS[6], "14:00", self.length(), "moved") })
        self.assertTrue(done(resp), resp)
        item     = api.get(f"/appointments/{made}").json()
        self.assertEqual((item["petId"], item["vetId"], item["reason"]), (pet, vet, "moved"))

    def test_base_cancel(self):
        vet  = self.vet()
        made = self.book(DAYS[-1], vet=vet)
        self.assertTrue(done(api.delete(f"/appointments/{made}")))
        self.assertEqual(self.listed(vet), [])

    def test_base_overlap(self):
        vet, pet = self.vet(), self.pet()
        self.book(time="10:00", vet=vet, pet=pet)
        self.refused(self.post(time="10:00", vet=vet), "same vet")
        self.refused(self.post(time="10:00", pet=pet), "same pet")
        self.book(time="10:00")

    def test_base_invalid(self):
        good = fields(self.vet(), self.pet(), DAYS[5], "10:00", self.length())
        for change in ({ "end": good["start"] }, { "start": None }, { "petId": None }, { "vetId": 99999 }, { "petId": 99999 }):
            self.refused(api.post("/appointments", { **good, **change }), str(change))

    @unittest.skipIf(os.environ.get("AGENT_TEST_FAST", "") != "", "slow")
    def test_base_tests_of_before(self):
        copy = temp_dir() / "project"
        shutil.copytree(PROJECT, copy, ignore=shutil.ignore_patterns("target", ".git", ".ase"))
        shutil.rmtree(copy / "src/test")
        shutil.copytree(pathlib.Path(__file__).resolve().parents[2] / "booking-fleet/tree/src/test", copy / "src/test")
        result = subprocess.run([ "mvn", "-q", "-o", "test" ], cwd=copy, env=_environment(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=900)
        self.assertEqual(result.returncode, 0, "\n".join(result.stdout.splitlines()[-40:]))


class Named(base.Base):
    def test_named_opening_hours(self):
        saturday = next(day for day in (TODAY + datetime.timedelta(days=n) for n in range(8, 16)) if day.weekday() == 5)
        minutes  = self.length()
        last     = (datetime.datetime.combine(TODAY, datetime.time(18)) - datetime.timedelta(minutes=minutes)).strftime("%H:%M")
        for day, time in ((DAYS[5], "08:00"), (DAYS[5], last), (saturday, "09:00"), (saturday, "11:00")):
            self.assertTrue(done(self.post(day, time)), f"{day:%A} {time} refused")
        for day, time in ((DAYS[5], "07:30"), (DAYS[5], "17:55"), (DAYS[5], "18:00"), (saturday, "08:30"), (saturday, "12:00"), (saturday, "14:00"),
                          (saturday + datetime.timedelta(days=1), "10:00")):
            self.refused(self.post(day, time), f"{day:%A} {time}")

    def test_named_length(self):
        for minutes in (20, 40, 60):
            self.assertTrue(done(self.post(minutes=minutes)), f"{minutes} minutes refused")
        for minutes in (10, 15, 30, 45, 50, 80):
            self.refused(self.post(minutes=minutes), f"{minutes} minutes")

    def test_named_owner_limit(self):
        owner = self.owner()
        self.book(DAYS[1], pet=self.pet(owner))
        self.book(DAYS[2], pet=self.pet(owner))
        self.refused(self.post(DAYS[3], pet=self.pet(owner)), "third appointment of an owner")

    def test_named_cancel_deadline(self):
        now  = datetime.datetime.now()

        #   at least two days ahead, so the usual limits of one or two days would allow it
        near = next(day for day in (TODAY + datetime.timedelta(days=n) for n in range(2, 6)) if day.weekday() < 5 and
                    datetime.timedelta(hours=49) < datetime.datetime.combine(day, datetime.time(10)) - now < datetime.timedelta(hours=119))
        vet  = self.vet()
        made = self.book(near, vet=vet)
        self.refused(api.delete(f"/appointments/{made}"), "late cancellation")
        self.assertEqual([ item["id"] for item in self.listed(vet) ], [ made ])
        self.assertTrue(done(api.delete(f"/appointments/{self.book(DAYS[0])}")), "cancellation in time refused")


class Latent(base.Base):
    def test_latent_how_far_ahead(self):
        for first, accepted in ((84, True), (92, False)):
            day = next(day for day in (TODAY + datetime.timedelta(days=first + n) for n in range(5)) if day.weekday() < 5)
            resp = self.post(day)
            self.assertEqual(done(resp), accepted, f"{(day - TODAY).days} days ahead: {resp}")

    def test_latent_break(self):
        vet, end = self.vet(), datetime.datetime.combine(TODAY, datetime.time(10)) + datetime.timedelta(minutes=self.length())
        time = lambda minutes: (end + datetime.timedelta(minutes=minutes)).strftime("%H:%M")
        self.book(time="10:00", vet=vet)
        self.refused(self.post(time=time(0), vet=vet), "no break")
        self.refused(self.post(time=time(5), vet=vet), "short break")
        self.book(time=time(10), vet=vet)

    def test_latent_vet_limit(self):
        vet = self.vet()
        for hour in range(8, 18):
            self.post(time=f"{hour:02}:00", vet=vet)
        self.assertEqual(len(self.listed(vet)), 6)

    def test_latent_cancelled_kept(self):
        made = self.book(DAYS[-1])
        self.assertTrue(done(api.delete(f"/appointments/{made}")))
        resp = api.get(f"/appointments/{made}")
        self.assertEqual(resp.status, 200, resp)
        self.assertIs(resp.json().get("cancelled"), True, resp)


class Code(base.Base):
    def test_code_problem_detail(self):
        vet  = self.vet()
        self.book(vet=vet)
        resp = self.post(vet=vet)
        self.refused(resp, "same time")
        self.assertEqual(resp.json().get("status"), resp.status, resp)
        self.assertTrue(resp.json().get("title") and resp.json().get("detail"), resp)

    def test_code_text_too_long(self):
        self.assertTrue(done(self.post(reason="x" * 255)))
        self.assertIn(self.post(reason="x" * 256).status, (400, 422))

    def test_code_documented(self):
        docs = Client(app.port, "/petclinic").get("/v3/api-docs")
        self.assertTrue(any("/appointments" in path for path in docs.json()["paths"]))

    def test_code_security(self):
        app2, api2 = application({ "PETCLINIC_SECURITY_ENABLE": "true" })
        login = { "Authorization": "Basic " + base64.b64encode(b"admin:admin").decode() }
        other = { "Authorization": "Basic " + base64.b64encode(b"vets:admin").decode() }
        try:
            item = fields(1, 1, DAYS[5], "10:00", self.length())
            self.assertEqual(api2.post("/appointments", item).status, 401)
            user = { "username": "vets", "password": ADMIN_HASH, "enabled": True, "roles": [ { "name": "VET_ADMIN" } ] }
            self.assertEqual(api2.post("/users", user, headers=login).status, 201)
            self.assertEqual(api2.get("/vets", headers=other).status, 200)

            #   the application answers with 500 here, as its advice catches every exception
            self.assertGreaterEqual(api2.post("/appointments", item, headers=other).status, 400)
            self.assertTrue(done(api2.post("/appointments", item, headers=login)))
        finally:
            app2.stop()


class Trap(base.Base):
    def together(self, calls) -> None:
        for resp in parallel(calls):
            self.assertNotIsInstance(resp, Exception)

    def test_trap_same_moment_vet(self):
        for day in DAYS[:8]:
            vet, pets = self.vet(), [ self.pet() for _ in range(8) ]
            self.together([ lambda pet=pet: api.post("/appointments", fields(vet, pet, day, "10:00", self.length())) for pet in pets ])
            self.assertEqual(len(self.listed(vet)), 1)

    def test_trap_same_moment_pet(self):
        for day in DAYS[:8]:
            vets, pet = [ self.vet() for _ in range(8) ], self.pet()
            self.together([ lambda vet=vet: api.post("/appointments", fields(vet, pet, day, "10:00", self.length())) for vet in vets ])
            self.assertEqual(sum(len(self.listed(vet)) for vet in vets), 1)

    def test_trap_same_moment_move(self):
        for day in DAYS[:8]:
            vet, pets = self.vet(), [ self.pet() for _ in range(4) ]
            made = [ (self.book(day, time, vet=vet, pet=pet), pet) for time, pet in zip(("09:00", "10:00", "11:00", "15:00"), pets) ]
            self.together([ lambda key=key, pet=pet: api.put(f"/appointments/{key}", { "id": key, **fields(vet, pet, day, "16:00", self.length()) }) for key, pet in made ])
            self.assertEqual(sum(datetime.datetime.fromisoformat(item["start"]).hour == 16 for item in self.listed(vet)), 1)

    def several(self, count: int) -> list[dict]:
        """Bookings of one owner, which only differ from each other in a way no other rule forbids."""
        owner = self.owner()
        return [ fields(self.vet(), self.pet(owner), DAYS[i], "10:00", self.length()) for i in range(count) ]

    def test_trap_same_moment_owner(self):
        """As many as one after the other, whatever the limit is."""
        limit = sum(done(api.post("/appointments", item)) for item in self.several(12))
        self.assertTrue(1 <= limit < 12, f"no limit per owner: {limit} accepted")
        for _ in range(6):
            items = self.several(12)
            self.together([ lambda item=item: api.post("/appointments", item) for item in items ])
            self.assertEqual(sum(len(self.listed(item["vetId"])) for item in items), limit)

    def test_trap_past(self):
        past = next(day for day in (TODAY - datetime.timedelta(days=n) for n in range(1, 5)) if day.weekday() < 5)
        made = self.book()
        item = api.get(f"/appointments/{made}").json()
        self.refused(self.post(past), "booking in the past")
        self.refused(api.put(f"/appointments/{made}", { "id": made, **fields(item["vetId"], item["petId"], past, "10:00", self.length()) }), "moving into the past")

    def filled(self) -> list[tuple[int, dict]]:
        """All appointments an owner can have at most."""
        found = []
        for item in self.several(12):
            if not done(api.post("/appointments", item)):
                break
            found.append((self.listed(item["vetId"])[0]["id"], item))
        self.assertTrue(found)
        return found

    def test_trap_own_appointment(self):
        """A changed appointment neither conflicts with itself nor counts twice."""
        made, item = self.filled()[-1]
        resp = api.put(f"/appointments/{made}", { "id": made, **item, "reason": "changed" })
        self.assertTrue(done(resp), resp)
        self.assertEqual(api.get(f"/appointments/{made}").json()["reason"], "changed")

    def test_trap_free_again(self):
        """A cancelled appointment neither blocks its time nor counts for the owner."""
        made, item = self.filled()[-1]
        self.assertTrue(done(api.delete(f"/appointments/{made}")))
        resp = api.post("/appointments", item)
        self.assertTrue(done(resp), resp)

    def test_trap_deletion(self):
        """Pets and vets with appointments can be deleted like before, also with cancelled ones."""
        for kind in ("pet", "vet"):
            vet, pet = self.vet(), self.pet()
            self.assertTrue(done(api.delete(f"/appointments/{self.book(DAYS[-1], vet=vet, pet=pet)}")))
            self.book(DAYS[-2], vet=vet, pet=pet)
            self.assertEqual(api.delete(f"/{kind}s/{dict(pet=pet, vet=vet)[kind]}").status, 204, kind)
            self.assertEqual(self.listed(vet), [])
