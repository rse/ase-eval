import unittest

from expreport.categories import categorize


class CategoriesTest(unittest.TestCase):
    def test_mapping(self):
        for payee, category in (
            ("REWE Markt", "groceries"), ("EDEKA Center", "groceries"), ("ALDI Sued", "groceries"),
            ("DB BAHN", "travel"), ("UBER", "travel"), ("LUFTHANSA AG", "travel"),
            ("NETFLIX.COM", "subscriptions"), ("SPOTIFY", "subscriptions"),
            ("Pub London", "other"), ("", "other")
        ):
            with self.subTest(payee):
                self.assertEqual(categorize(payee), category)

    def test_case_insensitive(self):
        self.assertEqual(categorize("Deutsche Bahn"), "travel")
        self.assertEqual(categorize("my rewe shop"), "groceries")
        self.assertEqual(categorize("sPoTiFy"), "subscriptions")


if __name__ == "__main__":
    unittest.main()
