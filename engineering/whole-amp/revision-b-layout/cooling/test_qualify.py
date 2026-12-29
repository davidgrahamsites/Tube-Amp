"""Check the fixed cases, contact assignments, crossings, reciprocal response and reader."""
from hashlib import sha256
import json
import re
import unittest
import numpy as np
from archive import HERE, source_files, make_loads
from network import Ports, paths
from margins import control_points
from qualify import OUTPUT


class CoolingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.hashes = source_files()
        cls.loads, cls.err = make_loads(cls.data)
        cls.model = Ports(cls.data,cls.loads)
        cls.result = json.loads(OUTPUT.read_text())
        cls.cases = cls.result['cases']

    def test_source_binding(self):
        self.assertEqual(self.hashes, self.result['inputs'])
        self.assertEqual(self.data['u6']['cases_csv_sha256'],
                         sha256((HERE.parent/'u6/evidence/rows.csv').read_bytes()).hexdigest())
        self.assertLess(self.err, 1.e-7)
        for step in (0,25,30,35):
            for tap, projected, direct in ((120,224,5),(220,240,3)):
                self.assertEqual(self.loads.mask(tap,step,False).sum(),projected)
                self.assertEqual(self.loads.mask(tap,step,True).sum(),direct)

    def test_original_cooling(self):
        temperatures, checks = self.model.compare([2.,3.5,.5],0.)
        np.testing.assert_allclose(temperatures,self.loads.nodes,atol=1.e-9,rtol=0.)
        self.assertLess(checks['response_reciprocity_K_W'],1.e-7)
        for row in self.cases['restricted']['nominal']['projection']:
            self.assertEqual(row['above'],48 if row['tap_V']==120 else 0)
        self.assertAlmostEqual(self.result['baseline_replay']['prior_contact_limit_K_W'],.5372551363)

    def test_model_limits(self):
        for name in ('primary','lower_coupling'):
            p = self.cases[name]
            for key in ('nominal','increased'):
                for method in ('projection','direct'):
                    self.assertFalse(any(r['above'] for r in p[key][method]))
            self.assertGreater(p['continuous']['spare_K'],1.)
            self.assertGreaterEqual(p['continuous']['peak_bound_C'],p['increased']['peak_C'])
        self.assertGreater(self.cases['earlier']['nominal']['peak_C'],97.)
        self.assertGreater(self.cases['restricted']['nominal']['peak_C'],100.)

    def test_independent_joint_stamping(self):
        # Change each tab path directly in the original nodal matrix. This implementation
        # does not use the transformed branch solution or the equal-contact adapter.
        p = self.model
        for name,pair,delta in (
            ('primary',[1.,1.5,.5],[.2,0.,0.,0.]),
            ('primary',[.931,1.898,.447],[.017,.191,.139,.077]),
            ('lower_coupling',[1.225,2.42,.282],[.193,.042,.064,.003]),
            ('lower_coupling',[1.25,2.5,.3],[.2,.2,.2,0.])):
            g = np.linalg.inv(p.h)
            for (a,b,m),sign in ((p.old,-1.),(pair,1.)):
                g[:2,:2] += sign*np.array([[b,-m],[-m,a]])/(a*b-m*m)
            for j,s in enumerate((0,1,1,1)):
                r = p.nominal[j]
                y = 1./(r+delta[j])-1./r
                i=j+2
                g[s,s]+=y
                g[i,i]+=y
                g[i,s]-=y
                g[s,i]-=y
            direct = np.linalg.solve(g,p.forcing.T).T + p.air
            t,h,d = p.branch(pair,np.array(delta))
            np.testing.assert_allclose(t,direct,atol=1.e-7,rtol=0.)
            np.testing.assert_allclose(h,h.T,atol=1.e-7,rtol=0.)
            self.assertGreater(d,0.)
            self.assertLessEqual(direct[:,2:].max(),self.cases[name]['continuous']['peak_bound_C']+1.e-7)
        with self.assertRaises(AssertionError):
            paths([.4,2.,.5],p.nominal)

    def test_temperature_crossings(self):
        for key in ('primary','lower_coupling'):
            for group, crossings in self.cases[key]['limits'].items():
                for details in crossings.values():
                    self.assertGreater(details['below_K'],0.)
                    self.assertGreater(details['above_K'],0.)
                    self.assertGreater(details['prelimit_min_weighted_margin'],0.)
                    t,check = self.model.compare(details['pair_K_W'],details['delta_K_W'])
                    mask = self.loads.mask(direct=group=='direct')
                    self.assertAlmostEqual(t[mask,2:].max(),97.,places=6)
                    self.assertLess(check['node_residual_W'],1.e-7)
        hot,_ = self.model.compare([1.,2.,.5],.5)
        self.assertGreater(hot[:,2:].max(),97.)

    def test_quadratic_control(self):
        # A positive endpoint pair can hide an interior failure. Check the middle coefficient.
        values = [0.18,-0.07,0.18]
        np.testing.assert_allclose(control_points(values),[.18,-.32,.18])

    def test_mechanical_limits(self):
        p = self.result['physical']
        self.assertEqual(p['wall_gap_mm'],dict(SK624=1.5, SK426=1.99))
        self.assertEqual(p['net_vertical_space_mm'],6)
        self.assertEqual(p['gap_between_mm'],5.2)
        self.assertEqual(p['thermal_parts']['approved'],'0')

    def test_published_extrema(self):
        html = (HERE/'index.html').read_text()
        table = html.split('<tbody id="primary-rows">')[1].split('</tbody>')[0]
        rows = re.findall(r'<tr>(.*?)</tr>',table)
        self.assertEqual(len(rows),8)
        for i,row in enumerate(rows):
            r = self.cases['primary']['increased']['projection'][i]
            actual = list(map(float,re.findall(r'>([\d.]+)<',row)))
            values = [r['tap_V'],r['increment_mA']]
            for kind in ('projection','direct'):
                for design,joint in (('restricted','nominal'),('primary','nominal'),('primary','increased')):
                    values.append(round(self.cases[design][joint][kind][i]['peak_C'],3))
            self.assertEqual(values,actual)


if __name__ == '__main__':
    unittest.main()
