import unittest
from swaplib.enrich import build_index

class TestEnrich(unittest.TestCase):
    def test_index_maps_k14_to_labels(self):
        wps_orgs = [("Example Reserve", [
            {"name": "8612345600000031", "deviceId": 3346, "model": "Example Cam LTE",
             "inventoryStatus": "Deployed as North Gate", "organizationName": "Example Reserve"},
            {"name": "", "deviceId": 9},   # no name -> skipped
        ])]
        mir = [{"id": "42", "imei": "3522222200000048", "make": "Samsung", "model": "SM-A032"}]
        idx = build_index(wps_orgs, mir)
        self.assertIn("86123456000000", idx)
        self.assertIn("WPS camera #3346", idx["86123456000000"])
        self.assertIn("35222222000000", idx)
        self.assertIn("Miradore handset #42", idx["35222222000000"])
        self.assertNotIn("", idx)

if __name__ == "__main__":
    unittest.main()
