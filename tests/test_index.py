import unittest
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
from index_store import Memory, project, resolve


class TestIndex(unittest.TestCase):
    def test_racing_requests(self):
        store = Memory()
        raw = b"The bridge. Pass the mill!"
        key = sha256(raw).hexdigest()
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(lambda i: resolve(store, key, str(i), raw), range(40)))
        self.assertEqual(sum(bool(r[3]) for r in results), 1)
        self.assertEqual(len(store.docs), 1)
        self.assertEqual(project(results[1][0], ["words"])["places"], ["bridge", "mill"])
        self.assertNotIn("words", project(results[0][0], ["starts"]))
        self.assertEqual(project(results[0][0], ["lengths"])["lengths"]["median"], 2.5)

    def test_rejected(self):
        store = Memory()
        for example in [b"", bytes([255]), bytes([0]), b"?" * 5, b"a" * 129]:
            with self.assertRaises(ValueError):
                resolve(store, sha256(example).hexdigest(), "a", example)
        self.assertFalse(store.docs)
