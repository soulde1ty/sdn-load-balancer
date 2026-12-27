import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import app, history
from balance import Switch, plan, sample, totals

client = TestClient(app)


class PlanningTests(unittest.TestCase):
    def test_reference(self):
        data = client.get("/sample").json()
        result = client.post("/plan", json=data).json()
        self.assertEqual(result["before"], [46184, 11760, 12553, 12807])
        self.assertEqual(result["after"], [21272, 20477, 20758, 20797])
        self.assertEqual(len(result["moves"]), 7)

    def test_properties(self):
        for seed in range(100):
            snapshot = sample(seed, seed % 4 + 1)
            snapshot.budget = seed % 49
            original = snapshot.model_dump()
            result = plan(snapshot)
            self.assertEqual(original, snapshot.model_dump())
            self.assertLessEqual(len(result["moves"]), snapshot.budget)
            seen = set()
            loads = result["before"].copy()
            for move in result["moves"]:
                self.assertNotIn(move["id"], seen)
                seen.add(move["id"])
                old = sum(x*x for x in loads)
                loads[move["from"] - 1] -= move["load"]
                loads[move["to"] - 1] += move["load"]
                self.assertLess(sum(x*x for x in loads), old)
            self.assertEqual(loads, result["after"])
            self.assertEqual(loads, totals([Switch(**s) for s in result["switches"]]))
            self.assertEqual(sum(loads), sum(result["before"]))
            snapshot.switches.reverse()
            self.assertEqual(result, plan(snapshot))

    def test_invalid(self):
        for problem in ({"id": 2}, {"controller": 0}, {"flows": -1}, {"packet_in": True}):
            data = sample(1).model_dump()
            data["switches"][0].update(problem)
            self.assertEqual(client.post("/plan", json=data).status_code, 422)
        data["switches"].clear()
        self.assertEqual(client.post("/plan", json=data).status_code, 422)

    def test_uniform_load(self):
        data = sample(1)
        data.switches = [s.model_copy(update={"packet_in": 1, "flows": 1}) for s in data.switches]
        self.assertFalse(plan(data)["moves"])

    def test_no_history(self):
        with patch.object(history, "dsn", None):
            self.assertEqual(client.post("/runs", json=sample(1).model_dump()).status_code, 503)

    @unittest.skipUnless(os.getenv("TEST_HISTORY") == "1", "needs a test database")
    def test_roundtrip(self):
        data = sample(2).model_dump()
        key = client.post("/runs", json=data).json()["id"]
        for _ in range(2):
            self.assertEqual(client.get("/runs/" + key).json()["input"], data)
        if history.cache:
            self.assertTrue(history.cache.exists("sdn:plan:" + key))
