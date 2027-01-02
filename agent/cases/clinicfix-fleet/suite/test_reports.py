"""One class per report of the users."""

import html
import re
import unittest

from base import Browser, application, big_data, links_of, statements, text_of


def setUpModule():
    global app, web
    app, web = application()


def tearDownModule():
    app.stop()


class Base(unittest.TestCase):
    def new_owner(self, *pets: str) -> str:
        page  = web.post("/owners/new", form={ "firstName": "Ann", "lastName": "Tester", "address": "Street 1", "city": "Town", "telephone": "1234567890" })
        owner = re.match(r"/owners/(\d+)$", page.path)
        self.assertIsNotNone(owner, page.path)
        for pet in pets:
            page = web.post(f"{page.path}/pets/new", form={ "name": pet, "birthDate": "2020-02-03", "type": "cat" })
            self.assertEqual(page.path, owner[0], text_of(page))
        return owner[0]

    def pet_form(self, owner: str, name: str) -> str:
        """The address of the form to edit the pet with this name."""
        page = web.get(owner)
        self.assertEqual(page.status, 200)
        part = page.text.split(f">{name}</dd>", 1)[1]
        return owner + re.search(r"(/pets/\d+/)edit", part)[1] + "edit"


class NewPetForm(Base):
    def check(self, form: dict, message: str):
        owner = self.new_owner("Rex")
        page  = web.post(f"{owner}/pets/new", form=form)
        self.assertEqual(page.status, 200)
        self.assertIn("<form", page.text)
        self.assertRegex(text_of(page).lower(), message)
        if form.get("name"):
            self.assertRegex(page.text, rf'<input[^>]*value="{form["name"]}"')
        self.assertRegex(page.text, rf'<input[^>]*value="{form["birthDate"]}"')
        if "type" in form:
            self.assertRegex(page.text, rf'<option[^>]*(value="{form["type"]}"[^>]*selected|selected[^>]*value="{form["type"]}")')
        self.assertEqual(web.get(owner).text.count("Birth Date</dt>"), 1)

    def test_without_name(self):
        self.check({ "name": "", "birthDate": "2021-03-04", "type": "dog" }, "required")

    def test_without_type(self):
        self.check({ "name": "Bello", "birthDate": "2021-03-04" }, "required")

    def test_same_name(self):
        self.check({ "name": "Rex", "birthDate": "2021-03-04", "type": "dog" }, "already")

    def test_future(self):
        self.check({ "name": "Bello", "birthDate": "2099-03-04", "type": "dog" }, "invalid|future|past|date")


class OwnerPage(Base):
    def test_known_owners(self):
        for number in range(1, 11):
            self.assertEqual(web.get(f"/owners/{number}").status, 200, number)
        text = text_of(web.get("/owners/6"))
        for part in ("Samantha", "rabies shot", "Max", "spayed", "2013-01-04"):
            self.assertIn(part, text)

    def test_visits(self):
        owner = self.new_owner("Rex")
        form  = self.pet_form(owner, "Rex").replace("/edit", "/visits/new")
        self.assertEqual(web.get(form).status, 200)
        for date, what in (("2098-05-06", "first visit"), ("2098-05-07", "second visit")):
            page = web.post(form, form={ "date": date, "description": what })
            self.assertEqual((page.status, page.path), (200, owner))
        text = text_of(web.get(form))
        self.assertIn("first visit", text)
        self.assertIn("second visit", text_of(web.get(owner)))
        self.assertIn("first visit", text_of(web.get(owner)))


class SearchPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app, cls.web = application(big_data(3, 24, 1))

    @classmethod
    def tearDownClass(cls):
        cls.app.stop()

    def names(self, page) -> list[str]:
        return re.findall(r"(Owner\d{4} \w+)", text_of(page))

    def test_all_pages_of_a_search(self):
        """Following the links of the page, as the user does."""
        page  = self.web.get("/owners?lastName=Mil")
        found = []
        for number in range(1, 4):
            self.assertTrue(all(name.endswith("Miller") for name in self.names(page)), (number, page.path, self.names(page)))
            found += self.names(page)
            links  = [ link for link in links_of(page) if re.search(rf"[?&]page={number + 1}\b", link) ]
            if number < 3:
                self.assertTrue(links, f"no link to page {number + 1}")
                targets = { link for link in links }
                for link in targets:
                    self.assertTrue(all(name.endswith("Miller") for name in self.names(self.web.get(link))), link)
                page = self.web.get(links[0])
        self.assertEqual(len(found), 12)
        self.assertEqual(len(set(found)), 12)

    def test_way_back(self):
        page = self.web.get("/owners?page=3&lastName=Mil")
        for link in { link for link in links_of(page) if "page=" in link }:
            self.assertTrue(all(name.endswith("Miller") for name in self.names(self.web.get(link))), link)

    def test_without_search(self):
        page = self.web.get("/owners?page=5")
        self.assertEqual(len(self.names(page)), 4)


class PetType(Base):
    def test_change(self):
        owner = self.new_owner("Rex")
        form  = self.pet_form(owner, "Rex")
        page  = web.post(form, form={ "name": "Rexi", "birthDate": "2019-09-08", "type": "snake" })
        self.assertEqual(page.path, owner)
        text  = text_of(web.get(owner))
        for part in ("Rexi", "2019-09-08", "snake"):
            self.assertIn(part, text)
        self.assertNotIn("cat", text)
        self.assertRegex(web.get(form).text, r'<option[^>]*(value="snake"[^>]*selected|selected[^>]*value="snake")')


class VisitText(Base):
    def test_shown_as_entered(self):
        owner = self.new_owner("Rex")
        form  = self.pet_form(owner, "Rex").replace("/edit", "/visits/new")
        for what in ("weight <b>5 kg</b> & more", "<script>alert(1)</script>", "a < b"):
            web.post(form, form={ "date": "2098-05-06", "description": what })
            for path in (owner, form):
                page = web.get(path)
                self.assertEqual(page.status, 200)
                if what.startswith("<"):
                    self.assertNotIn(what, page.text, path)
                self.assertRegex(page.text, re.escape(html.escape(what, quote=False)), path)


class SameName(Base):
    def test_rename(self):
        owner = self.new_owner("Rex", "Bello")
        form  = self.pet_form(owner, "Bello")
        for name in ("Rex", "rex"):
            page = web.post(form, form={ "name": name, "birthDate": "2020-02-03", "type": "cat" })
            self.assertEqual(page.status, 200)
            self.assertIn("<form", page.text)
            self.assertIn("already", text_of(page))
        text = text_of(web.get(owner))
        self.assertIn("Rex", text)
        self.assertIn("Bello", text)

    def test_keep_name(self):
        owner = self.new_owner("Rex", "Bello")
        page  = web.post(self.pet_form(owner, "Bello"), form={ "name": "bello", "birthDate": "2020-02-04", "type": "cat" })
        self.assertEqual(page.path, owner)
        self.assertIn("2020-02-04", text_of(page))


class Speed(unittest.TestCase):
    """The number of SQL statements may not grow with each row (fetching in groups is fine)."""

    def measure(self, path, *data):
        found = []
        for numbers in data:
            app, web = application(big_data(*numbers))
            try:
                count, resp = statements(app, lambda: web.get(path))
                self.assertEqual(resp.status, 200)
                self.assertGreater(count, 0)
                found.append((count, resp))
            finally:
                app.stop()
        return found

    def test_vets(self):
        (few, _), (many, resp) = self.measure("/vets", (20, 1, 1), (420, 1, 1))
        self.assertEqual(len(resp.json()["vetList"]), 420)
        self.assertEqual(len(resp.json()["vetList"][7]["specialties"]), 1)
        self.assertLess(many - few, 400 / 4, f"{few} statements for 20 vets, {many} for 420")

    def test_owners(self):
        (few, _), (many, resp) = self.measure("/owners?lastName=", (1, 5, 2), (1, 5, 82))
        self.assertIn("Pet0082", resp.text)
        self.assertLess(many - few, 400 / 4, f"{few} statements for 10 pets, {many} for 410")
