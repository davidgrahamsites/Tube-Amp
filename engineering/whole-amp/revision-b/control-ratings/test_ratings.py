"""Verify the published thresholds, loads and land geometry by independent arithmetic."""
import json
import unittest
from copy import deepcopy
from decimal import Decimal as D
from pathlib import Path
import ratings
import record

HERE=Path(__file__).resolve().parent
RECEIPT=json.loads((HERE/"results.json").read_text())
TEST=RECEIPT["results"]
PAGE=(HERE/"index.html").read_text()


class Derating(unittest.TestCase):
    def test_exact(self):
        r=D(5049)
        power=D("15.75")**2/r
        d=TEST["derating"]
        self.assertAlmostEqual(d["current_mA"],float((power/r).sqrt()*1000))
        self.assertAlmostEqual(d["pulse_50us_uJ"],float(50*power))
        self.assertAlmostEqual(d["ambient_at_rating_C"],float(155-850*power))
        for t,v in d["limiting_5100"].items():
            p=min(D(".1"),D(155-int(t))/850)
            self.assertAlmostEqual(v["allowance_mW"],float(1000*p))
            self.assertAlmostEqual(v["working_V"],float((r*p).sqrt()))
            self.assertAlmostEqual(v["used_pct"],float(power*100/p))
        self.assertLess(d["low_60mW_at90_mW"],1000*power)
        self.assertEqual(d["rail_full"]["100000"]["at_90_C"]["working_V"],75)
        self.assertEqual(ratings.allowable(155),0)
        for t in (-56,156,float("nan")):
            with self.assertRaises(ValueError):
                ratings.allowable(t)

    def test_branches(self):
        for k,v in TEST["cases"].items():
            b=v["resistors"]
            a,r,p=(b[f]["ohm"]*.99 for f in ("R10","R13","R15"))
            feed,shunt,j=99000.,32670.,33.
            # Use Norton equivalents at SD_CMD and MUTE_CMD.
            sd=(15/j-50e-6*shunt/(feed+shunt))/(1/j+1/a+1/(feed+shunt))
            mute=(15/r)/(1/r+1/j+1/(feed+p))
            mode=(15/feed-50e-6)/(1/feed+1/shunt)
            check=(sd**2/a,(15-mute)**2/r,p*(mute/(feed+p))**2,mode**2/shunt)
            for ref,w in zip(("R10","R13","R15","R16"),check):
                self.assertAlmostEqual(b[ref]["stress15_mW"],1000*w,places=10)
                self.assertLess(b[ref]["coarse_excess_K"],.000182)
                self.assertGreater(b[ref]["pull_only_bound_C"],b[ref]["peak15_C"]["0.125"])
            self.assertLess(b["R13"]["peak15_C"]["0.125"],80.)
        self.assertGreater(TEST["cases"]["equal"]["resistors"]["R10"]["peak15_C"]["0.125"],80.)

    def test_wrong_load_rejected(self):
        rows=record.read(record.E/"board-loads.json")["results"]
        for dx in (-1e-5,.01):
            row=deepcopy(rows["thin-bound-low-424-C20-stress-equal"])
            row["parts_W"]["R10"]+=dx
            with self.assertRaises(AssertionError):
                ratings.validate_load(row)

    def test_clearances(self):
        layout=RECEIPT["layout"]
        self.assertEqual(set(layout["positions"]),{"R3","R4","R6","R10","R13","R15"})
        self.assertLess(2*.825,(2.8+.8)/2)
        for pattern,rows in layout["trial_mm"].items():
            for row in rows.values():
                self.assertGreater(row["copper"]["mm"],.20)
                self.assertGreater(row["any_drill"]["mm"],.245)
                self.assertGreater(row["courtyard_box"]["mm"],0)
                self.assertGreater(row["silk_lines"]["mm"],.1)
            half=1.5 if pattern=="nominal" else 1.4
            self.assertAlmostEqual(rows["R10"]["any_drill"]["mm"],140.5-138.42-half-.15)
            self.assertAlmostEqual(rows["R15"]["copper"]["mm"],min(2.225-half,{"minimum":.8,"gap85":.85,"nominal":1}[pattern]))
        self.assertEqual(layout["trial_mm"]["nominal"]["R15"]["copper"]["obstacle"],"U2.14")

    def test_report(self):
        self.assertFalse(any(RECEIPT[k] for k in ("release","order","hardware_verified")))
        for code,offer in RECEIPT["listings"].items():
            for field in (code,offer["model"],offer["url"],f'{offer["each_CNY"]:.4f}'):
                self.assertIn(field,PAGE)
        for name,data in TEST["cases"].items():
            for ref,z in data["resistors"].items():
                fields=[name+" · "+ref,f'{z["ohm"]/1000:g}',f'{z["base15_mW"]:.4f}']
                fields.append(f'{z["stress15_mW"]*1e6:.2f} nW' if ref=="R15" else f'{z["stress15_mW"]:.4f}')
                fields.append(f'{z["ideal_high_mW"]:.5f}')
                fields.extend(f'{z["peak15_C"][key]:.3f}' for key in ("0.5","0.25","0.125"))
                self.assertIn("".join("<td>"+s+"</td>" for s in fields),PAGE)


if __name__=="__main__":
    unittest.main()
