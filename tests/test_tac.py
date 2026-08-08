import json, tempfile, unittest, pathlib
from swaplib.tac import load_tac_models

class TestTac(unittest.TestCase):
    def test_load_missing_returns_empty(self):
        self.assertEqual(load_tac_models(pathlib.Path("/no/such/file.json")), {})

    def test_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "t.json"
            p.write_text(json.dumps({"35123456": {"model": "x", "class": "camera-modem"}}))
            self.assertEqual(load_tac_models(p)["35123456"]["class"], "camera-modem")

if __name__ == "__main__":
    unittest.main()
