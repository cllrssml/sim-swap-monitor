import json, tempfile, unittest, pathlib
from swaplib.baseline import FileBaselineStore
from swaplib.sink import StagingErSink

class TestAdapters(unittest.TestCase):
    def test_baseline_roundtrip_and_missing(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "sub" / "baseline.json"
            store = FileBaselineStore(p)
            self.assertEqual(store.load(), {})            # missing -> {}
            store.save({"A": {"imei": "1", "mb": 0.0}})
            self.assertEqual(store.load(), {"A": {"imei": "1", "mb": 0.0}})

    def test_staging_sink_writes_all_events(self):
        with tempfile.TemporaryDirectory() as d:
            p = pathlib.Path(d) / "pending.json"
            sink = StagingErSink(p)
            sink.file_swap({"event_type": "sim_swap", "priority": 300})
            sink.file_swap({"event_type": "sim_swap", "priority": 100})
            n = sink.flush()
            self.assertEqual(n, 2)
            self.assertEqual(len(json.loads(p.read_text())), 2)

if __name__ == "__main__":
    unittest.main()
