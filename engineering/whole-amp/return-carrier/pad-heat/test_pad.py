"""Independent sizing, energy and limiting checks on the saved variants."""
import itertools
import math
import unittest
import xml.etree.ElementTree as ET
import calculate as job
import drawing
import footprint
import network
import patterns

class Pad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=job.json.loads(job.PLAN.read_text())
        cls.r=job.json.loads(job.OUT.read_text())

    def test_reference(self):
        self.assertFalse(self.r['release'] or self.r['hardware_verified'])
        for key,value in self.r['inputs'].items():
            self.assertEqual(job.digest(job.HERE/key),value)
        match=footprint.inspect()
        self.assertEqual(match,job.json.loads((job.HERE/'evidence/source.json').read_text()))
        self.assertEqual(match['geometry'],'selected')
        self.assertEqual(match['land_mm'],.60)
        self.assertEqual((match['inside'],match['footprint_holes'],match['points']),(0,0,32))
        self.assertFalse(match['native_board_checked']or match['applied_mask_verified'])
        self.assertEqual(match['centers_expected_mm'][0],[62.05,26.95])
        self.assertEqual(match['centers_expected_mm'][-1],[65.95,37.05])
        self.assertEqual(drawing.OUTPUT.read_text(),drawing.draw())
        root=ET.fromstring(drawing.draw())
        self.assertEqual(len(root.findall('.//{*}circle')),112)

    def test_geometry(self):
        geo=self.r['geometry']
        for key,shape in patterns.layouts(self.d):
            d=geo[key]
            centers=[(x*i,y*j)for x,y in shape['holes']for i,j in itertools.product((-1,1),repeat=2)]
            self.assertEqual(len(set(centers)),d['vias'])
            self.assertEqual(sum(abs(a)<2.055 and abs(b)<2.18 for a,b in centers),d['inside'])
            gap=min(math.dist(a,b)-.2 for a,b in itertools.combinations(centers,2))
            self.assertAlmostEqual(d['bore_gap_mm'],gap)
            self.assertGreaterEqual(gap,.45)
        self.assertAlmostEqual(geo['ti_open']['nominal_x_inner_lip_mm'],.005)
        self.assertAlmostEqual(geo['ti_open']['possible_empty_volume_to_paste_ratio'],.353392888638)
        self.assertEqual(geo['ti_cap']['open_inside'],0)
        self.assertAlmostEqual(geo['ends_32']['aperture_to_hole_mm'],.37)
        self.assertAlmostEqual(geo['ends_32']['legacy_component_hole_gap_mm'],.155)
        self.assertAlmostEqual(geo['ends_32']['in2_web_between_rows_mm'],-.15)
        self.assertAlmostEqual(geo['selected']['in2_web_between_rows_mm'],-.20)
        self.assertAlmostEqual(geo['selected']['aperture_to_land_mm'],.17)
        self.assertAlmostEqual(geo['selected']['ring_mm'],.2)
        self.assertAlmostEqual(geo['selected']['via_shift_gap_mm'],.22)
        self.assertAlmostEqual(geo['selected']['via_land_to_shifted_mask_mm'],.095)

    def test_wrong_array(self):
        shape=dict(patterns.layouts(self.d))['selected']
        grid=[(i*x,j*y,.60,.20)for x,y in shape['holes']for i,j in itertools.product((-1,1),repeat=2)]
        for wrong in [grid[:-1],grid[:-1]+grid[:1],grid[:-1]+[(1.95,5.05,.55,.20)],
                      grid[:-1]+[(1.95,5.05,.60,.25)],grid[:-1]+[(1.95,1.95,.60,.20)]]:
            with self.assertRaises(AssertionError):footprint.verify_grid(self.d,wrong,'trial')

    def test_physics(self):
        for k,test in self.r['cases'].items():
            v={**self.d['base'],**self.d['tests'][k]}
            p=v['plating_um']*.001
            area=math.pi*p*(.2+p if v['drill_is_finished']else .2-p)
            length=1.6-v['foil_um'][0]/1000
            for name,case in test.items():
                self.assertAlmostEqual(case['barrel_area_mm2'],area)
                self.assertAlmostEqual(sum(case['single_via_K_W']),length/(.4*area))
                self.assertAlmostEqual(case['in1_edge_W']+case['back_edge_W'],1.,7)
                self.assertLess(case['node_residual_W'],1.e-8)
                self.assertGreater(case['first_vias_W'],case['deep_vias_W'])
                self.assertGreater(case['deep_vias_W'],0.)
                self.assertLess(case['first_vias_W'],1.)
                if k=='normal':
                    peak=max(max(row)for row in case['front_quarter_K'])
                    self.assertTrue(0.<peak<case['local_K_W'])
            self.assertLess(test['ti_cap']['local_K_W'],test['ends_32']['local_K_W'])
            self.assertLess(test['ends_32']['local_K_W'],test['ends_16']['local_K_W'])
            self.assertLess(test['ti_cap']['local_K_W'],test['selected']['local_K_W'])
            self.assertLess(test['selected']['local_K_W'],test['ends_16']['local_K_W'])

    def test_sensitivity(self):
        c=self.r['cases']
        for k,g in c['normal'].items():
            for a,b in [('thick','thin'),('near','far'),('high_k','low_k'),
                        ('smaller','larger'),('rim_joint','center_joint'),('normal','no_power')]:
                self.assertLess(c[a][k]['local_K_W'],c[b][k]['local_K_W'])
            self.assertLess(abs(c['fine'][k]['local_K_W']-g['local_K_W']),.11)

    def test_independent_one_dimensional(self):
        # A series bridge with two parallel last branches has a closed solution.
        model=network.Network()
        import numpy as np
        model.link(np.array([3,2,2]),np.array([2,1,0]),np.array([1.,.5,1.]))
        t,_,_=model.solve(np.array([1.,.5,0.,0.]))
        self.assertAlmostEqual(t[-1],.25*(1.+1./(.25+.5)))

if __name__=='__main__':unittest.main()
