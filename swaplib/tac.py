import json, pathlib, sys
from swaplib.core import tac_of, classify

TACJSON = pathlib.Path(__file__).parent.parent / "tac_models.json"


def load_tac_models(path):
    p = pathlib.Path(path)
    return json.loads(p.read_text()) if p.exists() else {}


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    models = load_tac_models(TACJSON)
    for imei in argv:
        c = classify(imei, models)
        print(f"{imei}  TAC {tac_of(imei):8}  {c['class']:12} {c['model']:28} priority={c['priority']}")


if __name__ == "__main__":
    main()
