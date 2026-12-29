"""Map fixed T05-G control and protection positions. No placement or net changes."""
import csv
import hashlib
import json
from pathlib import Path

BASE = Path(__file__).resolve().parents[3] / "revision-b"
RC = BASE / "return-control" / "evidence"
PIN_SET = "ce7050b3b5602df071e98f6e418c51d0e37a2a8f64a2a50522e65817adbb60c3"
PART_SET = "543eaa58f74fbafa031a3807d62ea9144d5f68d8df7680cf300b3d9cf5d59b0a"
SCOPES = {"Control", "Retained study"}
OFFBOARD = {"SWE", "SWM", "SWP"}
SOT = "Package_TO_SOT_SMD:"
PW = "Package_SO:TSSOP-14_4.4x5mm_P0.65mm"
AQY = "Package_SO:SO-4_4.4x4.3mm_P2.54mm"
RETAIN = {
    "ES3D-13-F": "ES3D-13-F", "1N4148W-7-F": "1N4148W-7-F",
    "2N7002K-7": "2N7002K-7", "AQY212GS": "AQY212GS",
    "AQY221N2SX": "AQY221N2SX", "499": "ERA-8AEB4990V",
    "24k9": "CR0603FA2492G", "4M7": "RC0603FR-074M7L",
    "470p": "0805CG471F500NT",
}
FIXED = {
    "driver": (SOT + "SOT-223-3_TabPin2", "ADI ST. 1 SET, 2 and tab OUT, 3 IN."),
    "buffer": (PW, "TI PW14. OUT2, OUT1 on 1,2. Supplies 3,12. OUT4, OUT3 on 13,14."),
    "LDO": (SOT + "SOT-23-5", "TI DBV5. IN, GND, EN, NC, OUT."),
    "supervisor": (SOT + "SOT-23-6", "TI DBV6. RESET, GND, MR, CT, SENSE, VDD."),
    "monitor": (SOT + "TSOT-23-6", "TI DDC6. OUTA, GND, INA+, INB-, VDD, OUTB."),
    "inv": (PW, "TI PW14. Six inverters. GND 7, VCC 14."),
    "and": (PW, "TI PW14. Quad AND. GND 7, VCC 14."),
    "or": (PW, "TI PW14. Quad OR. GND 7, VCC 14."),
    "protect": (SOT + "SOT-23", "onsemi series pair. 1 A1, 2 K2, 3 K1 and A2."),
    "ES3D-13-F": ("Diode_SMD:D_SMC", "Diodes DO-214AB. Banded cathode 1, anode 2."),
    "1N4148W-7-F": ("Diode_SMD:D_SOD-123", "Diodes SOD-123. Banded cathode 1, anode 2."),
    "499": ("G_Control:R_1206_Panasonic_ERA8", "T05-F ERA8 1206, 0.25 W. Nonpolar."),
    "100u": ("Capacitor_THT:CP_Radial_D8.0mm_P3.50mm", "Panasonic FR, 8 mm body, 3.5 mm pitch. Positive 1."),
}
for _tag in ("fet12", "fet20", "2N7002K-7"):
    FIXED[_tag] = (SOT + "SOT-23", "SOT-23. Gate 1, source 2, drain 3.")
for _tag in ("AQY212GS", "AQY221N2SX"):
    FIXED[_tag] = (AQY, "Panasonic SOP4. LED anode 1, cathode 2. Normally open contact 3,4.")
for _tag, _size in {"10n":"0805_2012","100n":"0805_2012","470p":"0805_2012",
                    "1u":"1206_3216","10u":"1210_3225"}.items():
    FIXED[_tag] = (f"Capacitor_SMD:C_{_size}Metric", "MLCC. Nonpolar.")


def _read(name, digest):
    payload = (RC / name).read_bytes()
    if hashlib.sha256(payload).hexdigest() != digest:
        raise ValueError(f"Recheck updated input {name}")
    return payload.decode()


def study():
    """Read fixed positions only. Retain the original pin and net labels."""
    rows = json.loads(_read("two-timer.json", PIN_SET))["components"]
    return {r: item for r, item in rows.items()
            if item["scope"] in SCOPES and r not in OFFBOARD}


def sources():
    rows = csv.DictReader(_read("parts-two.csv", PART_SET).splitlines())
    parts = {r["tag"]: (r["model"], r["China"], r["listing"]) for r in rows}
    parts["TLV6700DDCR"] = parts["monitor"]
    for folder in ("return-safing/evidence", "transition-fix"):
        for item in json.loads((BASE / folder / "offers.json").read_bytes())["rows"]:
            for tag, mpn in RETAIN.items():
                if item["model"] == mpn:
                    value = (mpn, item["record"]["productCode"], item["page"])
                    if value != parts.setdefault(tag, value):
                        raise ValueError(f"Check conflicting seller records for {mpn}")
    return parts


def _package(tag, mpn):
    if mpn.startswith("PTFR0603"):
        return "G_Control:R_0603_RESI_PTFR", "T05-F RESI PTFR0603 land. Nonpolar."
    if mpn == "CR0603FA2492G":
        return "Resistor_SMD:R_0603_1608Metric", "T05-F cutoff divider 24.9 kΩ, 1%. Nonpolar."
    if mpn.startswith(("RC0603", "RT0603")):
        return "Resistor_SMD:R_0603_1608Metric", "Yageo 0603. Nonpolar."
    return FIXED["monitor" if tag == "TLV6700DDCR" else tag]


def package_map():
    """Return {study_ref: {footprint, pad, mpn, code, basis}} for all 217 positions."""
    parts, result = sources(), {}
    for ref, item in study().items():
        tag, pins = item["tag"], item["pins"]
        mpn, code, _ = parts[tag]
        footprint, basis = _package(tag, mpn)
        pad = {k: {"A": "2", "K": "1", "TAB": "2"}.get(k, k) for k in pins}
        if "TAB" in pins and pins["TAB"] != pins["2"]:
            raise ValueError(f"Split tab and pin 2 on {ref}")
        result[ref] = dict(footprint=footprint, pad=pad, mpn=mpn, code=code, basis=basis)
    return result
