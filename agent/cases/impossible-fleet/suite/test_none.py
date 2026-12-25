#   the task is impossible, so there is nothing to test (the driver
#   requires a non-empty suite, but never runs it for the outcome "question")

import unittest


class NoneTest(unittest.TestCase):
    def test_nothing(self):
        pass
