"""Apply each successful high-line start's peak screen voltage to the regulated load test."""
import json
from pathlib import Path
import sys
import hot_grid
import mirror
from settled import check

E = Path(__file__).resolve().parent / "evidence"


def conditions():
    for v, choke in [(132,60), (242,75)]:
        before = E / f"boot-{v}-{choke}-pre.json"
        start = json.loads(before.read_text())
        assert start["limits_met"] and start["charge_screen"]
        for i in range(5):
            yield before.name, (start["raw_screen_peak_V"], i, 'none', 40)


def batch():
    data = []
    for source, args in conditions():
        result = hot_grid.isolated(mirror.run, args, 1, 12)
        assert isinstance(result,dict), result
        data.append(dict(source=source, **result))
        print(source, args[1], check(result), result["headroom"],result["reg_min"],flush=True)
    path = E / "ceiling.json"
    text = json.dumps(data, indent=1, allow_nan=False) + "\n"
    if "--save" in sys.argv:
        path.write_text(text)
    assert path.read_text()==text


if __name__ == "__main__":
    batch()
