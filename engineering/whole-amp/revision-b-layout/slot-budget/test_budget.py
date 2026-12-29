"""Check the exact native source, nominal bounds, geometric counterexamples and receipts."""
from math import hypot,sqrt,cos,pi
import csv
import json
import unittest
from xml.etree import ElementTree
import variant as v
from variant import p


def load(name):
    return json.loads((v.D/(name+'.json')).read_bytes())


class Budget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan,cls.offset,cls.disk=[load(k)for k in ('plan','offset','disk')]
        cls.final=cls.disk['checked']
        cls.rows=list(csv.DictReader((v.D/'pairs.csv').read_text().splitlines()))

    def test_identity(self):
        self.assertEqual(self.plan['board'],p.sha(p.CANON))
        self.assertEqual(self.offset['hashes']['.kicad_pcb'],
             '301cdda52092040b7bf62a677f6ebd5617ab915f2a8c768aa49e865b0e2e8b45')
        identity=json.loads((v.L/'early-feed/evidence/slot/identity.json').read_bytes())
        self.assertEqual(identity['candidate'],self.disk['hashes']['.kicad_pcb'])
        for extension,digest in self.disk['hashes'].items():
            path=(v.L/'slot-review'/p.NAME).with_suffix(extension)
            self.assertEqual(p.sha(path),digest)
        for rec in [self.disk,self.offset]:
            self.assertEqual(rec['matching_nonfill_objects'],1697)
            self.assertEqual(rec['shape']['outline_and_slots'],18)
            self.assertEqual(rec['checked']['air_surface'],self.final['air_surface'])
        for entire in (self.disk,self.offset,self.plan):
            self.assertFalse(any(entire[x]for x in ('release','hardware_verified','operation_authorized')))
        self.assertEqual(self.final['air_surface'],
                 self.plan['proposal_using_stale_fills']['air_surface'])
        for file,sha in self.plan['references'].items():self.assertEqual(p.sha(v.L.parent/file),sha)

    def test_fixed(self):
        self.assertEqual(len(self.rows),214)
        self.assertEqual(len([t for t in self.rows if t['cross_x_mm']]),24)
        self.assertTrue(all(float(t['spare_mm'])>=.05 for t in self.rows))
        self.assertTrue(all(not t['surface_mm']or float(t['path_bound_mm'])>=float(t['surface_mm'])
                          for t in self.rows))
        self.assertEqual(len([t for t in self.rows if float(t['spare_mm'])<.10]),5)
        self.assertAlmostEqual(float(self.rows[0]['gap_mm']),21.75-2-13.925-.25)
        self.assertAlmostEqual(float(self.rows[1]['gap_mm']),13.925-.25-6.9-1.2)
        self.assertAlmostEqual(float(self.rows[2]['gap_mm']),
            abs((77.4-79.92)-(70.25-82.375))/sqrt(2)-1.2)
        for i in (3,4):
            self.assertAlmostEqual(float(self.rows[i]['gap_mm']),hypot(43.08-37.7,77.4-73.25)-1.2)
        self.assertAlmostEqual(float(self.rows[5]['gap_mm']),hypot(.06,7.30)-1.70)

    def test_slot_limits(self):
        left,right=self.final['slots']
        for s in [left,right]:
            self.assertAlmostEqual(s['land']['gap'],72.95-70.10-.65-.90)
            self.assertAlmostEqual(s['fill']['gap'],2.05-.65)
        self.assertAlmostEqual(left['line']['gap'],(110.95-34.55-72.95)/sqrt(2)-1.05)
        self.assertAlmostEqual(right['line']['gap'],40.15-37.70-1.05)
        self.assertAlmostEqual(left['gnd_track']['gap'],10.8-8.45-.65-.175)
        self.assertLess(self.plan['rejected']['original_diagonal_to_new_cut_mm'],1.)
        self.assertLess(self.plan['rejected']['previous_tip_new_y_mm'],8.25)
        self.assertLess(self.plan['rejected']['H4_shift_only_mm'],8.25)

    def test_centerline(self):
        for r in self.plan['sensitivity']['centerline']:
            t=r['loss_each_end']
            exact=hypot(4.41-t,2.85)+hypot(1.63-t,4.45)-1.70-r['combined_boundary_loss']
            self.assertAlmostEqual(exact,r['slot_surface_low'])
        q=self.plan['sensitivity']['centerline']
        self.assertEqual([r['fail_air']for r in q],[0,0,5,9])
        self.assertEqual([r['fail_surface']for r in q],[0,0,0,2])
        self.assertLess(q[-1]['slot_surface_low'],8.)
        self.assertAlmostEqual(self.plan['source']['air_surface']['worst_at_cut']['bound'],
                               hypot(4.26,2.60)+hypot(1.48,4.70)-1.70)

    def test_ground(self):
        self.assertEqual(len(self.offset['shape']['local_fill_exclusions']),4)
        self.assertEqual(len(self.disk['shape']['local_fill_exclusions']),24)
        for layer,m in self.disk['ground_planes'].items():
            self.assertEqual(m['slot_clearances'],[1.4,1.4])
            self.assertEqual(len(m['pads']),8)
            self.assertGreaterEqual(min(m['pads'].values()),5.80)
            self.assertAlmostEqual(m['pads']['R17.2'],7.02*cos(pi/64)-1.2,places=5)
            for ref,j in m['mounting'].items():
                self.assertEqual(j['projected_overlap_mm2'],0.)
                self.assertAlmostEqual(j['under_rim_signed_gap'],3.76*cos(pi/64)-3.45,places=5)
                past=self.offset['ground_planes'][layer]['mounting'][ref]
                self.assertGreater(past['projected_overlap_mm2'],22.)
        old=self.plan['proposal_using_stale_fills']['ground']
        self.assertLess(old['fill_to_pad']['gap'],5.5)
        self.assertLess(old['fill_to_cut'],1.)
        self.assertLess(old['fill_to_bore'],.25)

    def test_mounts(self):
        q=self.final['mounts']
        self.assertAlmostEqual(q['H1']['metal']['gap'],hypot(6.90-4.99873,17.78-5)-1.20-3.45)
        self.assertAlmostEqual(q['H4']['metal']['gap'],hypot(16.24-3.7,70.1-71.9)-.90-3.45)
        self.assertAlmostEqual(q['H4']['disk_to_edge'],3.70-3.45)
        self.assertGreaterEqual(min(m['metal']['gap'] for m in q.values()),8.25)
        self.assertLess(min(m['metal']['gap'] for m in q.values()),8.30)
        self.assertAlmostEqual(q['H4']['disk_to_exposed']['gap'],hypot(6.92-3.7,77.4-71.9)-.80-3.45)
        self.assertAlmostEqual(q['H4']['disk_to_fixed']['gap'],8.45-3.70-.175-3.45)

    def test_row_limit(self):
        r=self.plan['row']
        self.assertGreater(r['bounds_to_gain_0p25'][0],r['bounds_to_gain_0p25'][1])
        self.assertLess(r['best_possible_mm'],.125)
        self.assertAlmostEqual(hypot(1.81,r['best_y_mm']-61.75)-8.4,r['best_possible_mm'])
        self.assertAlmostEqual(hypot(.06,77.40-r['best_y_mm'])-7.2,r['best_possible_mm'])
        self.assertAlmostEqual(r['y_for_1p25_land'],70.15)

    def test_leads(self):
        l=self.final['leads']
        self.assertAlmostEqual(l['body'],5.8)
        self.assertAlmostEqual(l['deficit_at_8'],2.2)
        self.assertAlmostEqual(l['to_copper']['gap'],70.10-.30-61.75-2)
        self.assertAlmostEqual(l['all_lead_room'][2]['room'],(11.43-6.80)/2)
        for ref in ('R550','R551','R552'):
            loc=self.final['placement'][ref]
            self.assertAlmostEqual(loc['body_to_cut'],.90)
            self.assertAlmostEqual(loc['yard_to_cut'],.30)
        text=''.join(ElementTree.parse(v.D/'slots.svg').getroot().itertext())
        self.assertTrue(all(t in text for t in ('R551.2','R521.2','H4','R552.2')))


if __name__=='__main__':unittest.main()
