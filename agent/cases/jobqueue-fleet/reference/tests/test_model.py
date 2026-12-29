"""Tests of the states and transitions."""

import unittest

from jobq.errors import RejectedError
from jobq.model import Model


def add(model: Model, at: int = 0, **values: object) -> int:
    job = { "id": model.next, "payload": "x", "priority": 0, "key": None, "after": [], "retries": 1, "backoff": 10, "due": at }
    return model.apply({ "op": "add", "at": at, "job": { **job, **values } }).id


def claim(model: Model, at: int, lease: int = 60) -> str:
    model.advance(at)
    return model.apply({ "op": "claim", "at": at, "id": model.find_ready().id, "expires": at + lease }).token


class TestModel(unittest.TestCase):

    def states(self, model: Model) -> list[str]:
        return [ model.state(job) for job in model.jobs.values() ]

    def test_states(self) -> None:
        model = Model()
        add(model)
        add(model, after=[ 1 ])
        add(model, due=5)
        self.assertEqual(self.states(model), [ "ready", "waiting", "delayed" ])
        model.advance(5)
        self.assertEqual(self.states(model), [ "ready", "waiting", "ready" ])

    def test_order(self) -> None:
        model = Model()
        for priority in ( 0, 5, 5, -1 ):
            add(model, priority=priority)
        self.assertEqual([ claim(model, 0) for _ in range(4) ], [ "2-1", "3-1", "1-1", "4-1" ])
        self.assertIsNone(model.find_ready())

    def test_expiry(self) -> None:
        model = Model()
        add(model)
        token = claim(model, 0)
        model.advance(59)
        self.assertEqual(model.find_token(token).id, 1)
        model.advance(60)
        self.assertRaises(RejectedError, model.find_token, token)
        self.assertEqual(self.states(model), [ "ready" ])
        claim(model, 60)
        model.advance(120)
        self.assertEqual(self.states(model), [ "failed" ])

    def test_backoff(self) -> None:
        model = Model()
        add(model, retries=2)
        for at, due in ( (0, 10), (10, 30) ):
            claim(model, at)
            self.assertEqual(model.apply({ "op": "fail", "at": at, "id": 1 }).due, due)
        claim(model, 30)
        self.assertEqual(model.apply({ "op": "fail", "at": 31, "id": 1 }).status, "failed")

    def test_dependencies(self) -> None:
        model = Model()
        add(model)
        add(model, after=[ 1 ])
        add(model, after=[ 2 ])
        add(model)
        model.apply({ "op": "cancel", "at": 0, "id": 1 })
        self.assertEqual(self.states(model), [ "cancelled", "cancelled", "cancelled", "ready" ])
        self.assertRaises(RejectedError, model.check_after, [ 1 ])
        self.assertRaises(RejectedError, model.check_after, [ 9 ])

    def test_clock(self) -> None:
        model = Model()
        add(model, at=100)
        model.advance(5)
        self.assertEqual(model.clock, 100)

    def test_snapshot(self) -> None:
        model = Model()
        add(model)
        add(model, after=[ 1 ])
        token = claim(model, 7)
        copy  = Model.load(model.dump())
        self.assertEqual(copy, model)
        self.assertEqual(copy.find_token(token).id, 1)
        copy.apply({ "op": "done", "at": 8, "id": 1 })
        copy.purge()
        self.assertEqual((self.states(copy), copy.next), ([ "ready" ], 3))


if __name__ == "__main__":
    unittest.main()
