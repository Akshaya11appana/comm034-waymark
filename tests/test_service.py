from io import BytesIO
import itertools
import unittest
import portal


class TestService(unittest.TestCase):
    def setUp(self):
        portal.store = portal.Memory()
        self.http = portal.web.test_client()

    def post(self, metrics, *files):
        return self.http.post("/compare", data={"metric": metrics,
            "drafts": [(BytesIO(data), name) for name, data in files]})

    def test_selections(self):
        options = ["words", "lengths", "starts"]
        for count in range(1, 4):
            for combo in itertools.combinations(options, count):
                reply = self.post(list(combo), ("a.txt", b"One path."))
                row = reply.json["rows"][0]
                self.assertEqual(set(row) & set(options), set(combo))

    def test_batch(self):
        reply = self.post(["words"], ("1.txt", b"Go."), ("2.txt", b"Wait."),
                          ("3.txt", b"Go.")).json
        self.assertEqual([r["state"] for r in reply["rows"]],
                         ["Analysed", "Analysed", "Shared"])
        self.assertEqual(self.post(["starts"], ("z.txt", b"Go.")).json["rows"][0]["state"],
                         "Cached")
        self.assertEqual(self.http.post("/publish", data={"ticket": reply["ticket"]})
                         .json["added"], 2)
        self.assertEqual(self.http.get("/report.json").json["summary"]["drafts"], 2)
        self.assertEqual(self.http.post("/publish").status_code, 403)

    def test_validation(self):
        for bad in [("x.exe", b"x"), ("a.txt", b""), ("a.txt", b"1" * 1048577)]:
            self.assertEqual(self.post(["words"], bad).status_code, 400)
        self.assertEqual(self.post([], ("a.txt", b"a")).status_code, 400)
        self.assertEqual(self.post(["words"], *[("a.txt", b"ok")] * 11).status_code, 400)
        self.assertEqual(self.post(["words"]).status_code, 400)
