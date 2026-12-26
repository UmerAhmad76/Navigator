import unittest

from agent.browser import execute
from agent.train import MODEL, features, joblib, parse

clf, rank = joblib.load(MODEL)


class Engine(unittest.TestCase):
    def test_threshold(self):
        self.assertEqual(parse("Export stock below 10", clf)["threshold"], 10)

    def test_bounds(self):
        for t in ["-1", "0", "1000", "3.5", "5 and 6"]:
            with self.assertRaises(ValueError):
                parse("Export stock below " + t, clf)

    def test_summary(self):
        self.assertEqual(parse("Read dashboard summary", clf)["intent"], "summary")

    def test_form(self):
        self.assertEqual(parse("Restock KB-101 with 8 units", clf)["sku"], "KB-101")

    def test_unknown(self):
        for t in [
            "delete everything",
            "open https://example.org",
            "do not restock KB-101 with 8 units",
        ]:
            with self.assertRaises(ValueError):
                parse(t, clf)

    def test_policy(self):
        with self.assertRaises(PermissionError):
            execute({"intent": "request"}, rank, None)

    def test_ranking(self):
        self.assertGreater(
            rank.predict_proba([features("New request", "Now New request")])[0, 1], 0.8
        )
