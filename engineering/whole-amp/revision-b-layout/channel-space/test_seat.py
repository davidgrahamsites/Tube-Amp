"""Check the installed board identity, independent distances, stress thresholds and tray data."""
import csv
from math import hypot,cos,sqrt,pi
import unittest
from reader import D,L,W,p,CANON,load


class Seat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a,cls.b,cls.c=(load(D/(k+'.json'))for k in ('bend','center','seat'))
        cls.fixed=cls.c['fixed']
        cls.rows=list(csv.DictReader((D/'pairs.csv').read_text().splitlines()))

    def test_source(self):
        self.assertEqual(load(L/'board-set/evidence/identity.json')['candidate'],p.sha(CANON))
        self.assertEqual(self.c['hashes']['.kicad_pcb'],p.sha(CANON))
        self.assertEqual(self.c['pair_list'],p.sha(D/'pairs.csv'))
        for k,digest in self.c['references'].items():self.assertEqual(p.sha(W/k),digest)
        for r in (self.a,self.b,self.c):
            self.assertFalse(any(r[k]for k in ('release','hardware_verified','operation_authorized')))
        self.assertEqual(len(self.a['below_air']),2)
        self.assertFalse(self.b['below_air'])
        self.assertLess(self.b['H4']['metal']['gap'],8.25)

    def test_route(self):
        def feed(x,y):
            u,v=x-14.385,y-58.
            self.assertTrue(0<(-.985*u+4.85*v)/(.985**2+4.85**2)<1)
            return abs(-.985*v-4.85*u)/hypot(.985,4.85)-.20
        self.assertAlmostEqual(self.fixed['feed_R17'],feed(8.10,58.98))
        self.assertAlmostEqual(self.fixed['feed_C12'],feed(21.75,61.75)-2.)
        self.assertAlmostEqual(self.fixed['near_HREF_R521'],hypot(43.08-37.5,77.4-73.3)-1.2)
        self.assertAlmostEqual(self.fixed['near_HREF_GND'],(37.5+67.68-31.95-61.75)/sqrt(2)-2.4)
        self.assertAlmostEqual(self.fixed['near_HREF_R551'],(45.03+70.04-37.50-67.68)/sqrt(2)-1.3)
        self.assertAlmostEqual(self.fixed['far_HREF_R533'],(77.4-79.92+82.675-70.25)/sqrt(2)-1.2)

    def test_all_pairs(self):
        self.assertEqual(len(self.rows),218)
        self.assertEqual(sum(bool(q['cross_x_mm']) for q in self.rows),24)
        for q in self.rows:
            for t in (10,15):
                direct=float(q['gap_mm_loss_'+str(t)])
                self.assertAlmostEqual(float(q['gap_mm'])-t/100,direct)
                self.assertGreaterEqual(direct,float(q['air_mm']))
                if q['surface_mm']:
                    self.assertGreaterEqual(float(q['path_bound_mm_loss_'+str(t)]),float(q['surface_mm']))

    def test_limits(self):
        for r in self.c['cases']:
            t=r['loss']
            self.assertAlmostEqual(r['direct'],hypot(7.36,.29)-1.70-t)
            self.assertAlmostEqual(r['surface_to_ground'],hypot(8.29,2.16)-2.90-t)
            self.assertAlmostEqual(r['slot_low'],hypot(4.76-t,2.91)+hypot(1.63-t,4.45)-1.70-t)
            self.assertEqual(r['cut_pairs'],24)
            self.assertEqual(r['min_width_if_both_walls_change']>=1,t<=.15)
        self.assertEqual([r['direct_fail']for r in self.c['cases']],[0,0,0,0,2,4])
        self.assertEqual([r['surface_fail']for r in self.c['cases']],[0,0,0,0,1,1])

    def test_hardware(self):
        q=self.c['heights']
        self.assertEqual(q['mounts']['H4']['tray_xy'],[34.2,75.45])
        self.assertAlmostEqual(q['mounts']['H4']['main_plan_gap'],hypot(1.29873,40.8))
        self.assertEqual((q['body_budget'],q['remaining_above_film'],q['clear_to_power_tails']),(41.7,.7,6))
        mounts=self.c['measurements']['mounts']
        self.assertAlmostEqual(mounts['H4']['metal']['gap'],hypot(12.44,2.16)-4.35)
        self.assertGreater(min(x['metal']['gap']for x in mounts.values()),8.25)
        self.assertAlmostEqual(self.c['measurements']['leads']['to_copper']['gap'],70.04-.30-61.75-2)

    def test_plane(self):
        self.assertEqual(len(self.c['exclusions']['local_fill_exclusions']),24)
        for plane in self.c['ground'].values():
            self.assertEqual(len(plane['pads']),8)
            self.assertGreater(min(plane['pads'].values()),5.80)
            self.assertEqual(plane['slot_clearances'],[1.40,1.40])
            for z in plane['mounting'].values():
                self.assertAlmostEqual(z['bore_gap'],3.76*cos(pi/64)-1.60,places=5)
                self.assertEqual(z['projected_overlap_mm2'],0.)
        f=self.c['projected']['final']
        self.assertAlmostEqual(f['plate_heater']['visible_mm2'],.5*.8*sqrt(2))
        self.assertEqual(f['plate_earlier'],0.)
        self.assertEqual(len(self.c['projected']['changes']),6)


if __name__=='__main__':unittest.main()
