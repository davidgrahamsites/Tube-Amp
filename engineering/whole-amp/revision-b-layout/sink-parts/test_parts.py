"""Check the 75 mm catalog readings and the passive tray alternatives."""
import itertools
import unittest
import numpy as np
import baseline
import calculate
import shell_model
import views


class Parts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=baseline.Source()
        cls.d=baseline.read(calculate.OUT)
        cls.r=cls.d['profiles']['results']
        cls.b=cls.d['bridges']

    def test_source(self):
        self.assertFalse(self.d['release'] or self.d['hardware_verified'])
        for name,value in self.d['inputs'].items():
            self.assertEqual(baseline.digest(baseline.W.parents[1]/name),value,name)
        self.assertEqual(self.d['cases'],464)
        for name,txt in views.products():self.assertEqual((views.ROOT/name).read_text(),txt)
        self.assertTrue(all(q['max_reference_error_K']<1.e-7 for q in self.d['replay'].values()))

    def test_profiles(self):
        for name,a,b in [('SK624',2.05,51.22),('SK426',3.50,42.86)]:
            x=self.d['profiles']['curves'][name]
            self.assertLess(abs(x['read_K_W']-a),.025)
            self.assertAlmostEqual(x['shortfall']['primary']['cut_pct'],b,2)
        self.assertEqual(self.r['vertical']['contact_combinations'],16)
        self.assertEqual(self.r['favorable']['nominal']['board']['120']['over'],20)
        self.assertEqual(self.r['vertical']['increased']['board']['120']['over'],48)
        self.assertEqual(self.r['vertical']['increased']['board']['220']['over'],0)
        self.assertEqual(self.r['horizontal_low']['increased']['board']['220']['over'],6)
        self.assertEqual(self.r['horizontal_high']['increased']['board']['220']['over'],8)

    def test_single_row(self):
        w=self.d['row_102_W']
        q=sum(w[k]for k in ('U5','U6','U7'))
        est=70+.5*w['U4']+3.50*q+4.2*w['U6']
        high=self.r['vertical']['increased']
        self.assertAlmostEqual(high['all_tabs']['120']['peak_C'],est)
        self.assertAlmostEqual(high['board']['120']['peak_C'],100.700375,6)
        self.assertEqual(high['board']['220']['index'],443)
        self.assertAlmostEqual(self.r['vertical']['worst_by_tap']['120']['peak_C'],100.709123,6)

    def test_geometry(self):
        for b in self.b.values():
            layout=b['fit']
            self.assertAlmostEqual(layout['smooth_area_m2'],.2113)
            for k,item in layout['centers'].items():
                self.assertEqual(item['compression_pct'],20)
                self.assertAlmostEqual(item['gap_mm']+item['y_mm'][1],128)
                self.assertAlmostEqual(item['pressure_example_N']/item['pad_area_m2'],103421.3594,3)
                for ref,gap in item['side_room_mm'].items():
                    self.assertGreaterEqual(gap,2.605)
                    self.assertTrue(item['x_mm'][0]<self.s.fit['tab_axes_mm'][ref]<item['x_mm'][1])
        self.assertAlmostEqual(self.b['compact']['fit']['centers']['SK624']['branch_K_W'],.30517857,7)

    def test_alternate(self):
        for style,d in self.b.items():
            self.assertLess(d['mesh_change_K'],.03)
            for grid in d['models']:
                rows=grid['models']
                for record in [*rows.values(),*grid['extras']]:
                    a,b,m=record['pair_K_W']
                    self.assertGreater(min(a,b),m)
                    self.assertLess(max(record['balance_W'],record['residual_W']),1.e-8)
                    for k in ('120','220'):
                        row=record['taps'][k]
                        w=self.s.watts[row['index']]
                        self.assertEqual(row['hot'],'U4')
                        self.assertAlmostEqual(row['peak_C'],70+(a+3.95)*w[0]+m*sum(w[1:]))
                for x,y in itertools.pairwise(sorted(map(int,rows))):
                    self.assertGreater(rows[str(x)]['taps']['120']['peak_C'],rows[str(y)]['taps']['120']['peak_C'])
        options=self.b['wide']['models'][-1]['models']
        self.assertEqual(options['19']['taps']['120']['over'],4)
        self.assertEqual(options['20']['taps']['120']['over'],0)
        self.assertFalse(options['33']['under_primary_ceilings'])
        self.assertTrue(options['34']['under_primary_ceilings'])

    def test_rectangular_pads(self):
        geometry=self.b['wide']['fit']
        for step in (5,2.5):
            sheet=shell_model.Sheet(self.s.spec['bridge_trial'],geometry,step)
            for j,key in enumerate(('SK624','SK426')):
                p=geometry['centers'][key]
                self.assertAlmostEqual(sheet.weight[:,j].sum(),1.,12)
                self.assertAlmostEqual(sheet.weight[:,j].max(),step**2*1.e-6/p['pad_area_m2'],12)

    def test_mirror(self):
        v=self.s.spec['bridge_trial']
        trial=self.b['compact']
        test=baseline.read(calculate.OUT)['bridges']['compact']['fit']
        for p in test['centers'].values():
            p['center_x_mm']=test['outer_xyz_mm'][0]-p['center_x_mm']
        solution=shell_model.Sheet(v,test,5).evaluate(12,.2)
        np.testing.assert_allclose(solution['pair_K_W'],trial['models'][0]['models']['12']['pair_K_W'],
                                   rtol=0,atol=1.e-8)


if __name__=='__main__':unittest.main()
