"""Verify native input identities and independent geometry relations without running KiCad."""
from math import hypot,sqrt
import json
import unittest
from xml.etree import ElementTree

import panel as p
import limits
import measure


class Spacing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old,cls.first,cls.new=(limits.read(k)for k in ('parent','first','guard'))
        cls.summary=limits.read('limits')

    def test_source(self):
        self.assertEqual(json.loads(json.dumps(limits.derive())),self.summary)
        identity=json.loads((p.L/'early-feed/evidence/identity.json').read_bytes())
        for stage,file,snapshot in [('source',p.SOURCE,self.old),('candidate',p.GUARD,self.new)]:
            self.assertEqual(p.sha(file),identity[stage])
            self.assertEqual(p.sha(file),snapshot['pcb'])
            self.assertEqual(p.sha(file.with_suffix('.kicad_pro')),snapshot['project'])
            self.assertEqual(p.sha(file.with_suffix('.kicad_dru')),snapshot['rules'])
            self.assertEqual(p.sha(p.R/'rules/spacing.py'),snapshot['spacing'])
            self.assertEqual(measure.versions(),snapshot['source'])
            self.assertFalse(any(snapshot[k]for k in ('release','operation_authorized','hardware_verified')))
        self.assertEqual(self.old['outline'],self.new['outline'])
        self.assertEqual(self.old['stack'],self.new['stack'])
        self.assertEqual(self.new['copper_counts']['track'],identity['tracks'])
        self.assertEqual(self.new['copper_counts']['via'],identity['vias'])
        self.assertEqual(self.new['copper_counts']['fill'],identity['zones'])
        self.assertAlmostEqual(sum(self.new['stack']['foil']+self.new['stack']['dielectric']),1.6)
        self.assertIn('elevation to plates surface',p.GUARD.with_suffix('.kicad_dru').read_text())

    def test_first_control(self):
        first=json.loads((p.L/'early-feed/evidence/three-path.json').read_bytes())
        self.assertEqual(first['board'],self.first['pcb'])
        self.assertEqual(first['parent'],self.old['pcb'])
        self.assertFalse(first['checks']['drc']['violations'])
        rows=self.first['rule_gaps']['flat_challenges']
        self.assertEqual(len(rows),21)
        self.assertTrue(all(x['reserve_mm']<0 for x in rows))
        self.assertAlmostEqual(rows[0]['distance_mm'],hypot(29.55-30.08,70-77.4)-.95-.8)
        self.assertLess(self.first['mounts']['H4']['high']['bore_edge_mm'],5.5)

    def test_slots(self):
        q=self.new['rule_gaps']['flat_challenges']
        self.assertEqual(len(q),24)
        self.assertTrue(all(x['via_x'] and x['minimum_path_mm']>=8 and
                            5.5<=x['distance_mm']<x['need_mm']==8 for x in q))
        self.assertAlmostEqual(q[0]['minimum_path_mm'],hypot(4.26,2.60)+hypot(1.48,4.70)-1.70)
        self.assertAlmostEqual(min(x['distance_mm']for x in q),hypot(.06,7.3)-1.7)
        self.assertEqual(len(self.new['slots']),2)
        for x in self.new['slots']:
            self.assertAlmostEqual(x['nearest_land']['distance_mm'],2.60-.65-.90)
            self.assertGreater(x['nearest_fill']['distance_mm'],1)
        self.assertAlmostEqual(self.new['slots'][0]['nearest_track']['distance_mm'],
                               (110.25-34.4-72.7)/sqrt(2)-.65-.4)
        self.assertAlmostEqual(self.new['slots'][1]['nearest_track']['distance_mm'],
                               hypot(40-37.7,72.7-72.55)-.65-.4)
        self.assertLess(self.summary['slot_to_land_with_0p06_shift_mm'],1.)

    def test_horizontal_clearance(self):
        groups=self.new['rule_gaps']['groups']
        for row in groups.values():
            self.assertGreaterEqual(row['air']['reserve_mm'],0)
            self.assertGreaterEqual(row['surface']['reserve_mm'],0)
            self.assertGreaterEqual(row['edge']['distance_mm'],5.5)
        self.assertAlmostEqual(groups['B_EARLY']['non_plane']['distance_mm'],13.925-6.9-1.2-.25)
        self.assertAlmostEqual(groups['B_EARLY']['non_plane']['distance_mm'],21.75-13.925-2-.25)
        self.assertAlmostEqual(groups['R551']['surface']['minimum_path_mm'],hypot(1.81,8.35)-2.90)
        self.assertLess(self.summary['corridor'][1]['gap_if_shift_0p05_mm'],5.5)

    def test_metal(self):
        holes=self.new['mounts']
        self.assertTrue(all(h['high']['metal_3p45_mm']>=8 for h in holes.values()))
        for k,target,r in [('H1','R17.2',1.2),('H4','R552.2',.9)]:
            at=holes[k]
            site=next(q for q in self.new['terminals']if q['part']==target)
            center=hypot(at['x']-site['x'],at['y']-site['y'])-r
            self.assertAlmostEqual(at['high']['bore_edge_mm'],center-1.60)
            self.assertAlmostEqual(at['high']['metal_3p45_mm'],center-3.45)
        self.assertLess(self.summary['mounts']['H4']['margin_with_0p15_shift_mm'],0)
        self.assertAlmostEqual(holes['H4']['disc_to_edge_mm'],.25)

    def test_opposite_layers(self):
        def crossing(stage):
            return next(r for r in stage['overlap']['pairs']if r['top']=='B_PRE'and r['base']=='HREF')
        self.assertEqual(crossing(self.old)['visible_mm2'],crossing(self.new)['visible_mm2'])
        self.assertGreater(crossing(self.first)['visible_mm2'],4.3)
        self.assertAlmostEqual(crossing(self.new)['visible_mm2'],.5*.8*sqrt(2),places=6)
        self.assertAlmostEqual(crossing(self.new)['gap_mm'],.18+.25+.18+2*.035)
        self.assertLess(self.new['overlap']['view_error_mm2'],1.e-6)
        pair=[q for q in self.new['overlap']['pairs']if {q['top'],q['base']}=={'B_PRE','B_EARLY'}]
        self.assertTrue(len(pair)>1 and all(q['visible_mm2']==0 for q in pair))

    def test_parts(self):
        parts=self.new['front']['components']
        self.assertAlmostEqual(parts['R550']['yard']['near'][0]['gap_mm'],47.62-45.38-2*1.06)
        self.assertAlmostEqual(self.summary['slot_to_nearest_yard_mm'],.05)
        self.assertAlmostEqual(self.summary['body_height_limit_mm'],41.7)
        self.assertAlmostEqual(self.summary['tail_to_floor_mm'],6)
        self.assertEqual(len(self.new['terminals']),8)
        self.assertAlmostEqual(self.new['terminals'][6]['x']-self.new['terminals'][7]['x'],11.43)
        self.assertTrue(all(x['pad']==[1.8,1.8]and x['bore']==1.0 for x in self.new['terminals'][2:]))
        svg=ElementTree.parse(p.D/'guard.svg')
        self.assertTrue(all(k in ''.join(svg.getroot().itertext())for k in p.REFS))


if __name__=='__main__':
    unittest.main()
