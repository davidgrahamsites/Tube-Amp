"""Check the two short-run tables against the individual switching cycles."""
from html.parser import HTMLParser
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Table(HTMLParser):
    def __init__(self):
        super().__init__()
        self.data = []
        self.body = False
        self.column = 0
        self.inside = False

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.body = dict(attrs).get("id") in ("levels", "amperes")
        if not self.body:
            return
        if tag == "tr":
            self.column = 0
        if tag == "td":
            self.column += 1
            self.inside = self.column > 1

    def handle_endtag(self, tag):
        if tag == "table":
            self.body = False
        if tag == "td":
            self.inside = False

    def handle_data(self, data):
        if self.inside:
            self.data.append(float(data.strip().replace("−", "-")))


def check():
    def read(key):
        return json.loads((ROOT / "evidence" / (key + ".json")).read_text())

    first = read("driven")
    second = read("fitted-switching")
    assert first["limits_V"] == second["limits_V"]
    lo, hi = first["limits_V"]
    expected = []
    channels = []
    for doc, group, field, names in (
        (first, "rows", "pwm", ["choke:1", "choke:2", "cross:3", "cross:4"]),
        (second, "cases", "pulse", ["bound-low", "bound-high"]),
    ):
        assert not doc["hardware_verified"] and not doc["release"]
        assert len(doc[group]) == 3 * len(names)
        for key in names:
            for khz in (376, 400, 424):
                row, = [d for d in doc[group] if (d["key"], d["khz"]) == (key, khz)]
                reading = row[field]["reading"]
                v = reading["levels_Vpk"]
                assert len(v) == 5
                margin = min(min(cell - lo, hi - cell) for cell in v)
                assert abs(row["worst_cycle_margin_V"] - margin) < 1e-10
                expected.append(round(1000 * margin, 2))
                if doc is second:
                    channels.append(reading)
    assert sum(y < 0 for y in expected[:12]) == 6
    assert sum(y > 0 for y in expected[12:]) == 6
    for name in ("L1", "L2", "C17", "C18", "C_return", "low", "high"):
        for metric in ("rms_A", "abs_peak_A"):
            expected.append(round(max(row["channels"][name][metric] for row in channels), 5))
        expected.append(round(max(row["startup_to_end_abs_peak_A"][name] for row in channels), 5))
    html = Table()
    html.feed((ROOT / "driven.html").read_text())
    assert len(html.data) == len(expected) == 39
    for index, (actual, value) in enumerate(zip(html.data, expected, strict=True)):
        assert actual == value, (index, actual, value)
    print("readings.py verified 18 margins, 21 currents and 90 cycles")


if __name__ == "__main__":
    assert __debug__
    check()
