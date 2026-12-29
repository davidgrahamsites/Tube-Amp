"""Check only the supplemental matched stackups and their native geometry constraints."""
import json
import math
import unittest
import foil
import foil_topology as topology
import patterns


class Foil(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=json.loads(foil.INPUT.read_bytes())
        cls.plan=json.loads(foil.first.PLAN.read_bytes())
        cls.selected=dict(patterns.layouts(cls.plan))['selected']
        cls.results={k:json.loads((foil.HERE/'evidence'/f'foil-{k}.json').read_bytes())for k in (35,70)}

    def test_controls(self):
        self.assertEqual(foil.first.digest(foil.first.OUT),self.d['controls_sha256'])
        for evidence in self.results.values():
            self.assertEqual(evidence['conditions'],topology.verify(self.plan,self.d))
            self.assertFalse(evidence['release']or evidence['hardware_verified'])
            self.assertEqual(set(evidence['results']),set(self.d['trials']))
            for file,digest in evidence['inputs'].items():
                self.assertEqual(foil.first.digest(foil.HERE/file),digest)

    def test_plane(self):
        ref=self.d['reference']
        self.assertLess(1.30-self.selected['pad']-2*ref['rule_gap_mm'],ref['min_fill_mm'])
        for record in self.results.values():
            base,alt=[record['results'][name]for name in ('refined','refined_alt')]
            for v in (base,alt):
                for span in v['contour']['row_spans_mm']:self.assertAlmostEqual(span,5.001,3)
                self.assertLess(abs(v['contour']['area_delta_mm2']),.08)
            self.assertLess(alt['grid_power_before_drilling_mm2'],ref['power_mm2'])
            self.assertGreater(base['grid_power_before_drilling_mm2'],ref['power_mm2'])
            self.assertLess(abs(alt['local_K_W']-base['local_K_W']),.001)

    def test_dimensions_and_paths(self):
        cross=math.pi*(.100**2-.082**2)
        for outer,record in self.results.items():
            t=outer/1000
            core=record['layers']['core_mm']
            self.assertAlmostEqual(2*(t+.2+.018)+core,1.6)
            stages=[.2+(t+.018)/2,core+.2+1.5*.018+t/2]
            for check,length in zip(record['results']['nominal']['single_via_K_W'],stages,strict=True):
                self.assertAlmostEqual(check,length/(.4*cross))
            for sample in record['results'].values():
                self.assertAlmostEqual(sample['in1_edge_W']+sample['back_edge_W'],1.,8)
                self.assertLess(sample['node_residual_W'],1.e-9)
                self.assertAlmostEqual(sample['core_mm'],core)
                self.assertTrue(0.<sample['deep_vias_W']<sample['first_vias_W']<1.)

    def test_foil_comparison(self):
        a,b=[self.results[t]['results']for t in (35,70)]
        for k in self.d['trials']:
            self.assertGreater(a[k]['local_K_W'],b[k]['local_K_W'])
            self.assertEqual(a[k]['grid_power_before_drilling_mm2'],b[k]['grid_power_before_drilling_mm2'])
        for trial in (a,b):
            self.assertLess(abs(trial['nominal']['local_K_W']-trial['refined']['local_K_W']),.08)
            self.assertLess(trial['nominal']['local_K_W'],trial['no_power']['local_K_W'])
        self.assertAlmostEqual(a['nominal']['local_K_W']-b['nominal']['local_K_W'],3.39718,5)
        self.assertGreater(b['nominal']['back_edge_W'],a['nominal']['back_edge_W'])


if __name__=='__main__':unittest.main()
