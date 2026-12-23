from pathlib import Path
import statistics
import unittest

import reader as r


class TestReader(unittest.TestCase):
    def test_public_file_functions(self):
        file = Path("examples/02-short.txt")
        self.assertEqual(r.frequent_words(file)[0], ("bend", 1))
        self.assertEqual(len(r.sentence_starts(file)), 4)
        self.assertEqual(r.sentence_lengths(file)["total"], 17)

    def test_text(self):
        row = r.scan("The blue gate?! Dr. Dee’s BLUE.    1.5 km… The")
        self.assertEqual(row["words"]["blue"], 2)
        self.assertEqual(row["words"]["dee's"], 1)
        self.assertNotIn("the", row["words"])
        self.assertEqual(row["starts"]["the"], 2)
        self.assertEqual(row["bins"], {3: 2, 2: 1, 1: 1})

    def test_reference(self):
        for n in range(1, 24):
            values = [(i * 31) % 7 + 1 for i in range(n)]
            row = r.moments(r.Counter(values))
            self.assertAlmostEqual(row["sd"], statistics.pstdev(values))
            self.assertAlmostEqual(row["median"], statistics.median(values))
            self.assertAlmostEqual(row["mean"], statistics.mean(values))

    def test_limits_and_ties(self):
        row = r.scan(" ".join(f"w{i:03}." for i in reversed(range(62))))
        self.assertEqual(r.rank(row["words"], 50)[-1], ("w049", 1))
        self.assertEqual(r.rank(row["starts"], 30)[-1], ("w029", 1))
        self.assertEqual(len(r.STOP), 127)
        self.assertIsNone(r.moments(r.scan("?!")["bins"])["median"])
