"""Replay measurements and verify limits, including failures and stale-input defenses."""
from math import hypot
from xml.etree.ElementTree import fromstring
from unittest.mock import patch
import unittest
import native as n
import orient as a
import study


class Review(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=study.review()

    def test_signed_and_trial(self):
        q=self.g
        study.check(q)
        self.assertFalse(any(q[k] for k in ('release','operation_authorized','hardware_verified')))
        self.assertEqual([r['footprints']for r in q['native'].values()],[215,140,94,94])
        self.assertEqual([r['hash'][:12]for r in q['native'].values()],
                         ['7c8d1b6e07e4','8971c4f5af52','4d348ce9d669','59be53dcddeb'])
        files=study.products(q)
        for key in ('tray.svg','side.svg'):
            tree=fromstring(files[key])
            self.assertEqual(tree.attrib['role'],'img')
            self.assertTrue(tree.find('{*}desc').text)
            self.assertNotIn('href=',files[key])
        with patch.object(n,'sha',return_value='bad'):
            self.assertRaises(AssertionError,n.board,n.read(n.NATIVE),'main')

    def test_horizontal(self):
        t=self.g['tray']
        for k in ('main','power'):
            for q in t['boards'][k]['mounts'].values():
                self.assertEqual(q['tray_xy'],[round(c+u,7)for c,u in zip((30.5,3.25),q['board_xy'])])
        mounts=t['boards']['power']['mounts']
        self.assertEqual(mounts['H4']['tray_xy'],[34.2,75.45])
        self.assertEqual(t['old_h4'][-1]['tray'],[34.2,75.15])
        self.assertAlmostEqual(t['boards']['power']['recess'],1.55/2**.5)
        c=self.g['columns']
        self.assertEqual([k for k,p in c.items()if p['axis_match']],['H1','H2'])
        self.assertEqual(c['H3']['diameter_through_both'],2.2)
        self.assertEqual(c['H5']['post_to_main_yard'],[-3.45,'JM902'])
        self.assertAlmostEqual(c['H6']['room_to_projected_3mm_shank'],-1.00127)
        v=self.g['vents']
        self.assertEqual([p['registration_error']for p in v['axes'].values()],[0.,0.])
        self.assertEqual(v['film_residual'],.7)

    def test_rigid_transform(self):
        def cross(u,v):
            return [u[(i+1)%3]*v[(i+2)%3]-u[(i+2)%3]*v[(i+1)%3]for i in range(3)]
        for k,pose in self.g['signed_poses'].items():
            s=pose['transform']
            normal=cross(s['board_axis_u'],s['board_axis_v'])
            self.assertEqual(normal==s['face_normal'],k!='reflected')
            self.assertEqual(s['determinant'],-1 if k=='reflected'else 1)
        g=self.g['signed_poses']
        self.assertTrue(all(g['reverse'][r]['power_hit'] for r in ('JR1','JR5')))
        self.assertTrue(g['forward']['JR1']['main_hit'])
        self.assertFalse(g['forward']['JR5']['main_hit'])
        self.assertEqual(g['outward']['JR5']['to_left_wall'],-22.45)
        self.assertLess(g['shift5']['JR6']['stroke_H1'],0)
        self.assertAlmostEqual(g['shift7']['JR6']['finite_H1'],hypot(35.49873-33.11,12.75-8.25)-3.45)

    def test_centered_entry(self):
        active=self.g['signed_shift7']
        p=self.g['plug_trial']
        self.assertEqual(p['shell']['origin'],[9.75,11,7.70])
        for k in ('JR1','JR5'):
            self.assertEqual(p['plugs'][k]['z'],[66.2,81.2])
            self.assertEqual(p['plugs'][k]['to_top'],p['plugs'][k]['above_main'])
            self.assertEqual(p['plugs'][k]['above_main'],1.8)
        self.assertEqual(p['plugs']['JR6']['z'],[36.09,49.35])
        self.assertEqual(p['plugs']['JR1']['neighbors']['R612']['plan_area_mm2'],.0885)
        self.assertEqual(active['plugs']['JR1']['neighbors']['C601']['plan_area_mm2'],3.6075)
        self.assertNotIn('C601',p['plugs']['JR1']['neighbors'])
        self.assertEqual(active['window']['cap_length_limit'],-1.8)
        self.assertEqual(p['window']['cap_length_limit'],1.)
        self.assertEqual(p['window']['reserve_at_0p5_error'],1.3)
        self.assertEqual(p['window']['cap_and_plug_at_0p5_error'],.5)
        self.assertEqual(sum(len(v['refs'])for v in p['heights'].values()),83)
        self.assertEqual(min(v['edge']for v in p['heights'].values()),4.35)
        self.assertEqual(p['window']['min_slide'],5.95)
        self.assertEqual(p['window']['max_slide_with_rear_tab'],8.8)
        self.assertEqual(p['window']['overlap_needed_at_main'],11.60)

    def test_support(self):
        s=self.g['support']
        for n0,z in [('side_post',6.15),('power_post',9.),('main_tab_top',62.8)]:
            self.assertEqual(s[n0],z)
        tabs=[q['tab']for q in s['rows']['main'].values()]
        self.assertEqual(min(t['main']['courtyard']for t in tabs),[4.425,'J1009'])
        self.assertEqual(min(t['sink']for t in tabs),3.8)
        self.assertEqual(min(t['main']['land_or_via'][0]for t in tabs),7.7960696)
        self.assertEqual(tabs[-1]['gap_y_to_rear_tab'],1.8)
        for name,rows in s['rows'].items():
            for pt in rows.values():
                self.assertGreater(pt['courtyard'][0],0.)
                self.assertGreater(pt['land_or_via'][0],0.)
                self.assertTrue(all(x[0]>0 for x in pt['track_or_fill'].values()))
        self.assertEqual(s['thread_trial']['head_disk_residual'],.1)
        self.assertEqual(s['rows']['power']['H1']['land_or_via'][0],8.2706512)


if __name__=='__main__':
    if not __debug__: raise RuntimeError('Run without optimization.')
    unittest.main(verbosity=2)
