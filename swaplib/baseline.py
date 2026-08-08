import json, pathlib


class FileBaselineStore:
    """Persist the last-seen {iccid: {imei, mb}} map as JSON on disk.
    (GCP phase later swaps this for a GCS-object-backed store, same interface.)"""
    def __init__(self, path):
        self.path = pathlib.Path(path)

    def load(self):
        if not self.path.exists():
            return {}
        return json.loads(self.path.read_text())

    def save(self, mapping):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(mapping, indent=2, sort_keys=True))
