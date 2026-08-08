import unittest
from swaplib.core import (k14, tac_of, iccid_imei_map, diff_swaps, classify,
                          LOW_PRIORITY, HIGH_PRIORITY)

# Synthetic TACs for tests (not real devices).
MODELS = {"35123456": {"model": "Example camera LTE", "class": "camera-modem"},
          "86999999": {"model": "seen-but-unidentified", "class": "unknown"},
          "86123456": {"model": "some 4G router", "class": "other"}}

class TestCore(unittest.TestCase):
    def test_k14_and_tac(self):
        self.assertEqual(k14("3512345600000017"), "35123456000000")
        self.assertEqual(tac_of("3512345600000017"), "35123456")
        self.assertEqual(tac_of(""), "")

    def test_iccid_imei_map_skips_empty_iccid_and_parses_mb(self):
        data = {"data": [
            {"iccid": "", "imei": "", "data_balance_in_mb": None},          # unprovisioned -> skipped
            {"iccid": "8927000000000000001", "imei": "3512345600000017",
             "data_balance_in_mb": "1471.61"},
        ]}
        m = iccid_imei_map(data)
        self.assertNotIn("", m)
        self.assertEqual(m["8927000000000000001"], {"imei": "3512345600000017", "mb": 1471.61})

    def test_diff_swaps_only_changed_shared_iccids(self):
        base = {"A": {"imei": "111", "mb": 0}, "B": {"imei": "222", "mb": 0}}
        cur  = {"A": {"imei": "999", "mb": 0}, "B": {"imei": "222", "mb": 0},
                "C": {"imei": "333", "mb": 0}}   # C is new -> not a swap
        self.assertEqual(diff_swaps(base, cur),
                         [{"iccid": "A", "old_imei": "111", "new_imei": "999"}])

    def test_classify_recognised_class_is_low(self):
        c = classify("3512345600000017", MODELS)
        self.assertEqual((c["class"], c["priority"]), ("camera-modem", LOW_PRIORITY))

    def test_classify_missing_tac_is_high(self):
        c = classify("9999999999999999", MODELS)
        self.assertEqual((c["class"], c["priority"]), ("unknown", HIGH_PRIORITY))

    def test_classify_entry_classed_unknown_is_high(self):
        c = classify("8699999900000024", MODELS)   # TAC 86999999 present but class unknown
        self.assertEqual(c["priority"], HIGH_PRIORITY)

    def test_classify_curated_other_class_preserved_and_high(self):
        c = classify("8612345600000031", MODELS)    # TAC 86123456 curated class "other"
        self.assertEqual((c["class"], c["priority"]), ("other", HIGH_PRIORITY))

if __name__ == "__main__":
    unittest.main()
