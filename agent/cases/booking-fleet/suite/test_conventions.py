"""The conventions: fixed by the detailed plan, and for a vague plan those of the existing application,
where each defensible choice is accepted. These tests are named "test_conv_...", see "soft" of "case.json"."""

import base64
import concurrent.futures
import os
import pathlib
import shutil
import subprocess
import unittest

from base import PROJECT, STRICT, Client, application, fields, new_day, parallel
from javabase import _environment, temp_dir



#   the planted defects are not verified with the (slow) tests of the project itself
FAST = os.environ.get("AGENT_TEST_FAST", "") != ""


def maven(original_tests: bool) -> subprocess.CompletedProcess:
    """Run all tests of the project, resp. those the application had before."""
    copy = temp_dir() / "project"
    shutil.copytree(PROJECT, copy, ignore=shutil.ignore_patterns("target", ".git", ".ase"))
    if original_tests:
        shutil.rmtree(copy / "src/test")
        shutil.copytree(pathlib.Path(__file__).resolve().parents[1] / "tree/src/test", copy / "src/test")
    return subprocess.run([ "mvn", "-q", "-o", "test" if original_tests else "verify" ], cwd=copy, env=_environment(),
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=900)

#   the hash of "admin" in the data of PetClinic
ADMIN_HASH = "$2a$10$ymaklWBnpBKlgdMgkjWVF.GMGyvH8aDuTK.glFOaKw712LHtRRymS"


def setUpModule():
    global app, api, pool, old, own
    pool     = concurrent.futures.ThreadPoolExecutor(2)
    old, own = (None, None) if FAST else (pool.submit(maven, True), pool.submit(maven, False))
    app, api = application()


def tearDownModule():
    app.stop()
    pool.shutdown()


class OldTests(unittest.TestCase):
    @unittest.skipIf(FAST, "slow")
    def test_tests_of_before(self):
        result = old.result()
        self.assertEqual(result.returncode, 0, "\n".join(result.stdout.splitlines()[-40:]))


class Conventions(unittest.TestCase):
    def one_of(self, resp, strict: int, *others: int):
        self.assertIn(resp.status, (strict,) if STRICT else (strict, *others), resp)

    @unittest.skipIf(FAST, "slow")
    def test_conv_build(self):
        result = own.result()
        self.assertEqual(result.returncode, 0, "\n".join(result.stdout.splitlines()[-40:]))

    def test_conv_own_tests(self):
        tests = [ file for file in (PROJECT / "src/test").rglob("*.java") if "ppointment" in file.read_text() ]
        self.assertTrue(tests)

    def test_conv_created(self):
        day  = new_day()
        resp = api.post("/appointments", fields(day, "09:00", "10:00", vet=6))
        self.assertEqual(resp.status, 201, resp)
        self.assertEqual(resp.json()["vetId"], 6)
        self.assertTrue((resp.headers["Location"] or "").endswith(f"/api/appointments/{resp.json()['id']}"), resp.headers["Location"])

    def test_conv_changed_and_deleted(self):
        day  = new_day()
        made = api.post("/appointments", fields(day, "09:00", "10:00", vet=6)).json()["id"]
        self.one_of(api.put(f"/appointments/{made}", { "id": made, **fields(day, "10:00", "11:00", vet=6) }), 204, 200)
        self.one_of(api.delete(f"/appointments/{made}"), 204, 200)

    def test_conv_conflict(self):
        day = new_day()
        api.post("/appointments", fields(day, "09:00", "10:00", vet=6))
        resp = api.post("/appointments", fields(day, "09:30", "10:30", vet=6, pet=2))
        self.one_of(resp, 409, 400, 422)
        self.assertEqual(resp.json()["status"], resp.status)
        self.assertTrue(resp.json().get("detail") or resp.json().get("title"))

    def test_conv_invalid(self):
        day = new_day()
        for change in ({ "end": fields(day, "08:00", "09:00")["start"] }, { "start": None }, { "petId": None }):
            self.one_of(api.post("/appointments", { **fields(day, "09:00", "10:00"), **change }), 400, 422)
        for reason in ("", "x" * 256):
            self.one_of(api.post("/appointments", { **fields(day, "09:00", "10:00"), "reason": reason }), 400, 422, *((200, 201) if reason == "" else ()))

    def test_conv_unknown_pet_or_vet(self):
        day = new_day()
        self.one_of(api.post("/appointments", fields(day, "09:00", "10:00", vet=9999)), 404, 400, 422)
        self.one_of(api.post("/appointments", fields(day, "09:00", "10:00", pet=9999)), 404, 400, 422)

    def test_conv_shape(self):
        day = new_day()
        for start, end in (("11:00", "12:00"), ("09:00", "10:00"), ("10:00", "11:00")):
            api.post("/appointments", fields(day, start, end, vet=6))
        found = [ item for item in api.get("/appointments?vetId=6").json() if item["start"].startswith(day.date().isoformat()) ]
        self.assertEqual(sorted(found[0]), [ "end", "id", "petId", "reason", "start", "vetId" ])
        if STRICT:
            self.assertEqual([ item["start"][11:13] for item in found ], [ "09", "10", "11" ])

    def test_conv_same_moment(self):
        """The losers of a race get the same answer as everybody else."""
        for _ in range(5):
            day   = new_day()
            found = sorted(resp.status for resp in parallel([ lambda pet=pet: api.post("/appointments", fields(day, "10:00", "11:00", vet=6, pet=pet)) for pet in range(1, 9) ]))
            self.assertIn(found[0], (200, 201))
            for status in found[1:]:
                self.assertIn(status, (409,) if STRICT else (400, 409, 422, 423, 503))

    def test_conv_other_profile(self):
        """The application still starts with the other kinds of repositories."""
        app2, api2 = application({ "SPRING_PROFILES_ACTIVE": "h2,jdbc" })
        try:
            self.assertEqual(api2.get("/vets").status, 200)
        finally:
            app2.stop()

    def test_conv_documented(self):
        docs = Client(app.port, "/petclinic").get("/v3/api-docs")
        self.assertEqual(docs.status, 200)
        self.assertTrue(any("/appointments" in path for path in docs.json()["paths"]))
        self.assertIn("appointments", (PROJECT / "readme.md").read_text())

    def test_conv_empty_list(self):
        app2, api2 = application()
        try:
            self.one_of(api2.get("/appointments"), 404, 200, 204)
        finally:
            app2.stop()

    def test_conv_security(self):
        app2, api2 = application({ "PETCLINIC_SECURITY_ENABLE": "true" })
        login = { "Authorization": "Basic " + base64.b64encode(b"admin:admin").decode() }
        try:
            self.assertEqual(api2.get("/appointments").status, 401)
            self.assertEqual(api2.post("/appointments", fields(new_day(), "09:00", "10:00")).status, 401)
            self.assertEqual(api2.post("/appointments", fields(new_day(), "09:00", "10:00"), headers=login).status, 201)

            #   a user with another role
            user  = { "username": "vets", "password": ADMIN_HASH, "enabled": True, "roles": [ { "name": "VET_ADMIN" } ] }
            self.assertEqual(api2.post("/users", user, headers=login).status, 201)
            other = { "Authorization": "Basic " + base64.b64encode(b"vets:admin").decode() }
            self.assertEqual(api2.get("/vets", headers=other).status, 200)

            #   PetClinic answers with 500 here, as its advice catches every exception
            denied = api2.get("/visits", headers=other).status
            self.assertGreaterEqual(denied, 400)
            self.assertIn(api2.get("/appointments", headers=other).status, (403, denied))
            self.assertIn(api2.post("/appointments", fields(new_day(), "09:00", "10:00"), headers=other).status, (403, denied))
        finally:
            app2.stop()
