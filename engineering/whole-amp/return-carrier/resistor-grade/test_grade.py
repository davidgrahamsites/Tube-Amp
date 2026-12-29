"""Independent checks of supplier grades, possible mounting and retained limits."""
from pathlib import Path
import unittest
import json

DATA=json.loads((Path(__file__).resolve().parent/'results.json').read_bytes())
G=DATA['dimensions']
CALC=DATA['calculations']
Q=CALC['series_results']


class CheckGrade(unittest.TestCase):
    def test_hold(self):
        self.assertFalse(any(DATA[k]for k in ('release','hardware_verified','payment_confirmed',
                'delivery_confirmed','assembly_confirmed','ordered')))
        self.assertFalse(CALC['post_solder_guaranteed']or CALC['circuit_recomputed'])
        self.assertEqual(G['checked_files'],14)
        self.assertEqual(len(DATA['mainland']),20)

    def test_maker(self):
        for code in ('C51822132','C53280143','C53280145'):
            self.assertGreater(DATA['mainland'][code]['total'],0)
            self.assertFalse(any(code in q['ids']for q in Q.values()))
        self.assertEqual(DATA['mainland']['C47115530']['step'],5)
        for code in Q['R5_10_5']['ids']:
            self.assertEqual(DATA['mainland'][code]['step'],1)
            self.assertGreater(DATA['mainland'][code]['Guangdong'],0)

    def test_electrical(self):
        self.assertEqual(Q['R5']['nominal_ohm'],5490.)
        self.assertAlmostEqual(Q['R5']['temperature_ohm'],8.235)
        self.assertAlmostEqual(Q['R5_ptfr']['temperature_ohm'],3.294)
        self.assertAlmostEqual(Q['R6_precise']['worst_high_ohm'],10011.003)
        self.assertGreater(CALC['wrong_delta_percent'],2.)
        for name in ('R5_10_5','R5_10_10'):
            self.assertEqual(Q[name]['nominal_ohm'],5490.)
            self.assertEqual(Q[name]['cases'],16)
        self.assertAlmostEqual(Q['R5_10_5']['worst_high_ohm'],(2490*1.0006+3000*1.0003)*1.0002)
        self.assertAlmostEqual(Q['R5_10_5']['worst_low_ohm'],(2490*.9994+3000*.9997)*.9998)

    def test_pad(self):
        for ref,installed in G['installed'].items():
            self.assertEqual(installed['ptfr_in_range'],ref!='R5')
        self.assertEqual(G['installed']['R5']['span_width_gap_mm'],[2.45,.95,.85])
        trial=G['trial']['two']
        self.assertEqual(trial['contacts']['R5a.1']['pad_center_mm'],[114.8,91.])
        self.assertEqual(trial['contacts']['R5b.2']['pad_center_mm'],[117.,91.])
        self.assertAlmostEqual(trial['courtyard']['gap_mm'],.5)
        self.assertAlmostEqual(trial['external']['mm'],1.15)
        self.assertGreaterEqual(min(v['copper_beyond_trace_cap_mm']for v in trial['contacts'].values()),.19)
        self.assertFalse(any(row['native_drc']for row in G['trial'].values()))

    def test_midpoint(self):
        self.assertAlmostEqual(CALC['midpoint']['midpoint_area_mm2'],2.66)
        self.assertAlmostEqual(CALC['midpoint']['plate_only'][1]['pF'],8.8541878188*4.5*2.66e-6/2e-4)
        self.assertFalse(CALC['midpoint']['full_field_solved'])


if __name__=='__main__':unittest.main()
