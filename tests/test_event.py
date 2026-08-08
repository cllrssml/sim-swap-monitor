import unittest
from swaplib.event import build_event

class TestEvent(unittest.TestCase):
    def test_build_event_shape(self):
        swap = {"iccid": "8927000000000000001", "old_imei": "111", "new_imei": "999"}
        row = {"description": "Example Site A", "msisdn": "+270000000000", "data_balance_in_mb": "1833.0"}
        cls = {"model": "unknown", "class": "unknown", "priority": 300}
        ev = build_event(swap, row, "WPS camera #101 (…)", None, cls, 1900.0, "2026-08-08T10:00:00")
        self.assertEqual(ev["event_type"], "sim_swap")
        self.assertEqual(ev["priority"], 300)
        d = ev["event_details"]
        self.assertEqual(d["sim_label"], "Example Site A")
        self.assertEqual(d["old_imei"], "111")
        self.assertEqual(d["new_imei"], "999")
        self.assertEqual(d["new_device_class"], "unknown")
        self.assertEqual(d["vacated_device"], "WPS camera #101 (…)")
        self.assertEqual(d["landed_in_known_device"], "(unknown / not in WPS or Miradore)")
        self.assertEqual(d["data_balance_change_mb"], -67.0)   # 1833 - 1900
        self.assertEqual(d["detected_at"], "2026-08-08T10:00:00")

if __name__ == "__main__":
    unittest.main()
