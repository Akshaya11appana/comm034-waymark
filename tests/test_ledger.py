import unittest
from hashlib import sha256
from index_store import Memory, resolve
from ledger import report, publish


class TestLedger(unittest.TestCase):
    def setUp(self):
        self.store = Memory()

    def save(self, data):
        return resolve(self.store, sha256(data).hexdigest(), "name", data)[3]

    def test_refresh(self):
        ticket = self.save(b"One. Two three four. One")
        self.assertEqual(report(self.store)["summary"]["drafts"], 0)
        with self.assertRaises(PermissionError):
            publish(self.store, "Manual", ticket[:-2])
        self.assertEqual(publish(self.store, "Manual", ticket)["added"], 1)
        self.assertTrue(publish(self.store, "Manual", ticket)["current"])
        self.assertEqual(report(self.store)["summary"]["median"], 1)
        self.save(b"The mill. Two three. Two four.")
        self.assertEqual(publish(self.store, "Timer")["added"], 1)
        self.assertEqual(publish(self.store, "Timer")["added"], 0)
        data = report(self.store)
        self.assertEqual(data["summary"]["median"], 2)
        self.assertEqual(data["terms"][0]["word"], "two")
        self.assertEqual(data["terms"][0]["coverage"], 2)
        self.assertEqual(data["openings"][0]["times"], 3)
        self.assertEqual(len(data["history"]), 3)

    def test_conflict(self):
        self.save(b"Look. Left at the bridge.")
        original = self.store.swap
        def conflict(*args):
            self.store.swap = original
            publish(self.store, "Timer")
            return original(*args)
        self.store.swap = conflict
        self.assertEqual(publish(self.store, "Timer")["added"], 0)
        self.assertEqual(report(self.store)["summary"]["median"], 2.5)
