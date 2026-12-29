"""Test the mechanical equations, KiCad receipt and independent connection checks."""
import math,unittest,json
from pathlib import Path
from xml.etree import ElementTree as ET
from staging import HERE,digest,read,META,guard,SOURCE,PCB
import fit,draw

E=HERE/'evidence'
d=read(E/'checks.json')
c=d['copper']
q=d['geometry']


class TestFit(unittest.TestCase):
    def test_seal(self):
        self.assertEqual(guard()['board_hash'],d['source_hash'])
        self.assertEqual(digest(META),d['source_manifest'])
        self.assertTrue(d['source_unchanged'] and d['temporary_removed'])
        for k,h in d['factory'].items():self.assertEqual(digest(HERE/k),h)
        self.assertNotEqual(d['source_hash'],d['refilled_hash'])
        self.assertFalse(d['hardware_verified'] or d['operation_authorized'] or d['release'])
        r=read(E/'drc.json')
        self.assertEqual(d['exit_code'],0)
        for k in ('violations','unconnected_items','schematic_parity','ignored_checks'):self.assertEqual(r[k],[])

    def test_geometry(self):
        self.assertEqual(q,json.loads(json.dumps(fit.check())))
        u=q['diode']['D510']
        v=q['diode']['D511']
        expected=math.hypot(13.43-1.35,75-7.62-2.6-61.50126)-11.5
        for can,gaps in u['clearances'].items():
            self.assertAlmostEqual(gaps['centered'],expected,places=7)
            self.assertGreater(gaps['drift'],.51)
            self.assertLess(gaps['fab_guide'],1)
        self.assertAlmostEqual(v['clearances']['C29']['centered'],1.217113,places=6)
        self.assertEqual(len(q['screen']['retained_mm']),14)
        self.assertAlmostEqual(q['screen']['straight_predicted_gap_mm'],9.51271,places=5)
        self.assertAlmostEqual(u['lane_after_drift'],.07813,places=7)
        self.assertAlmostEqual(q['under_cable'],9.75)
        for k,r in q['diode'].items():
            for j,xy in enumerate(r['pads']):
                self.assertLess(math.dist(xy,c['local'][1]['pads'][k+'.'+str(j+1)]['xy']),1e-6)

    def test_copper(self):
        i=c['identity']
        self.assertEqual(i['updated'],['B_RAW','B_SCREEN','GND'])
        self.assertEqual(i['parts'],212)
        self.assertEqual(i['vias'],79)
        self.assertEqual(i['tracks'][0]+i['added']-i['removed'],i['tracks'][1])
        self.assertEqual(c['projection']['changes'],[])
        self.assertEqual(c['projection']['adjacent_hv_pairs'],[30,30])
        self.assertLess(c['projection']['worst_projection_disagreement_mm2'],1e-6)
        self.assertGreater(min(c['local'][1]['slots_mm'].values()),1)
        self.assertGreater(c['local'][1]['J1111_to_D511_mm'],10)
        self.assertLess(c['local'][1]['short_passage_spare_mm'],0)
        for window in c['planes']['windows'].values():
            self.assertGreater(window['gap_mm'],.599997)
            self.assertEqual(window['overlap_mm2'],0)
        for plane in c['planes']['planes'].values():
            for key in ('C29.2','C30.2','J1107.1'):
                a,b=plane['pads'][key]['fixed_disk_before_after_mm2']
                self.assertAlmostEqual(a,b,places=5)
        self.assertAlmostEqual(c['planes']['neck']['In6_width_mm'],1.624462,places=6)

    def test_single_open(self):
        old,new=c['barrels']
        self.assertEqual(old['D511.2'],['D510.2'])
        self.assertTrue(all(not failed for failed in new.values()))
        a,b=c['legs']
        self.assertTrue(a['B_SCREEN']['shared'])
        self.assertFalse(b['B_SCREEN']['shared'])
        self.assertTrue(all(w['both_can_tops']for w in b['B_RAW']['shared']))
        self.assertTrue(any(not w['both_can_tops']for w in b['B_RAW']['shared_bleed_feed']))
        self.assertTrue(all('C29.1'not in w['lost']for w in b['B_RAW']['loss_of_one_can']))

    def test_reader(self):
        path=E/'plan.svg'
        self.assertEqual(path.read_text(),draw.plan(d))
        self.assertIn('svg',ET.parse(path).getroot().tag)
        self.assertFalse(list(HERE.rglob('*.kicad*')))
        html=(HERE/'index.html').read_text()
        for item in ('Vocabulary key','1.017','1.217','hold','D511.2','R501.1','R546.1','evidence/drc.json'):
            self.assertIn(item,html)


if __name__=='__main__':unittest.main(verbosity=2)
