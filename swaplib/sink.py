import json, pathlib


class ErSink:
    def file_swap(self, event):
        raise NotImplementedError

    def flush(self):
        return 0


class StagingErSink(ErSink):
    """Local sink: collect events and write them to a JSON outbox for an operator
    to file into EarthRanger (one create-event call per entry). The GCP phase
    swaps this for a RestErSink that POSTs to ER directly, same interface."""
    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.events = []

    def file_swap(self, event):
        self.events.append(event)

    def flush(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.events, indent=2))
        return len(self.events)
