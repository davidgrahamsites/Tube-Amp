"""Independent fault injections. No CAD writes."""
from collections import Counter
import csv
import unittest

from package_map import package_map, study
from verify import ARCHIVE, audit, stock_records


class Packages(unittest.TestCase):
    def setUp(self):
        self.m, self.b = package_map(), study()

    def test_coverage(self):
        audit(self.m, self.b)
        self.assertEqual(Counter(i["scope"] for i in self.b.values()),
                         {"Control": 161, "Retained study": 56})
        self.assertFalse({"SWE", "SWM", "SWP", "U1", "U2", "J2", "JM"} & self.m.keys())

    def test_cross_reference(self):
        rows = stock_records(self.m)
        self.assertEqual(len(rows), 38)
        self.assertEqual(rows["AQY221N2SX"]["study_count"], 2)
        self.assertEqual(rows["AQY221N2SX"]["total"], 3)
        self.assertEqual(self.m["RUA4C"]["code"], "C100898")
        with (ARCHIVE/"pads.csv").open() as stream:
            rows = list(csv.DictReader(stream))
        self.assertEqual(len(rows), 621)
        self.assertEqual(len({(r["ref"],r["pad"]) for r in rows}), 620)
        self.assertEqual(len({(r["ref"],r["pin"]) for r in rows}), 621)

    def test_reject_changed_pins(self):
        for ref, pin, wrong in [("D1","A","1"), ("D2","K","2"), ("U10","TAB","3"),
                                ("K3","1","2"), ("U11","14","13"), ("Q10","3","2")]:
            with self.subTest(ref=ref):
                mapping = package_map()
                mapping[ref]["pad"][pin] = wrong
                with self.assertRaises(AssertionError):
                    audit(mapping, self.b)

    def test_reject_changed_nets(self):
        for ref, pin, wrong in [("DCL12","3","VP"), ("K3","4","LINN"), ("K4","2","LED3"),
                                ("U10","TAB","VP"), ("Q4","2","GND"), ("CAA","1","GND"),
                                ("U12","3","V3"), ("U25","4","NC25"), ("U4","5","VP")]:
            with self.subTest(ref=ref):
                board = study()
                board[ref]["pins"][pin] = wrong
                with self.assertRaises(AssertionError):
                    audit(self.m, board)

    def test_reject_different_ldo(self):
        self.m["U12"]["mpn"] = "TPS70933ADBVR"
        with self.assertRaises(AssertionError):
            audit(self.m, self.b)


if __name__ == "__main__":
    unittest.main()
