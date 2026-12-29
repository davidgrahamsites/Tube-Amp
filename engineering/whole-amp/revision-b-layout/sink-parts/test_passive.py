"""Verify the pad areas and recompute temperatures with independent heat flow variables."""
import unittest
import numpy as np
import baseline
import hybrid
import passive


class TipTrial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=baseline.Source()
        cls.data=baseline.read(passive.OUTPUT)
        cls.cases=cls.data['trials']

    def test_drawing(self):
        self.assertFalse(self.data['release'] or self.data['hardware_verified'])
        for name,value in self.data['inputs'].items():
            self.assertEqual(baseline.digest(baseline.W.parents[1]/name),value)
        frame=self.cases['central']['geometry']
        self.assertEqual(frame['end_gaps_mm'],[3.,3.])
        for name,n,width,gap in (('SK624',32,.4,1.5),('SK426',13,.8,1.99)):
            p=frame['centers'][name]
            self.assertAlmostEqual(p['area_mm2'],width*n*70)
            self.assertAlmostEqual(p['gap_mm'],gap)
            self.assertAlmostEqual(p['pad_K_W'],1000*gap/(6.3*n*width*70))
            self.assertAlmostEqual(p['area_mm2'],2*self.cases['partial']['geometry']['centers'][name]['area_mm2'])
            self.assertAlmostEqual(p['y_mm'][0],self.s.fit['boxes_mm'][name][3])
            self.assertAlmostEqual(p['y_mm'][1],128.)

    def test_equilibrium(self):
        for model in self.cases.values():
            self.assertLess(model['mesh_change_K'],.020)
            for d in [model['coarse'],model['fine']]:
                r=hybrid.matrix(d['wall']['pair_K_W'])
                f=hybrid.matrix(d['fin_K_W'])
                self.assertLess(max(d['wall']['balance_W'],d['wall']['residual_W']),1.e-8)
                for point in d['points']:
                    # Match drops down the two parallel paths at each individual base.
                    beta=point['eta']
                    q=np.linalg.solve(f+beta*r,beta*r@self.s.groups.T)
                    y=(r@(self.s.groups.T-q)).T
                    junctions=70+y[:,[0,1,1,1]]+self.s.watts*(self.s.board.nominal+d['tab_addition_K_W'])
                    for tap in (120,220):
                        chosen=junctions[self.s.board.loads.mask(tap=tap)]
                        t=point['taps'][str(tap)]
                        self.assertAlmostEqual(chosen.max(),t['peak_C'])
                        self.assertEqual(t['over'],int(np.sum(chosen.max(axis=1)>97)))
                    i=point['taps']['120']['index']
                    np.testing.assert_allclose(point['fin_W'],q[:,i],atol=1.e-10,rtol=0)
                    np.testing.assert_allclose(point['tray_W'],self.s.groups[i]-q[:,i],atol=1.e-10,rtol=0)
                    self.assertAlmostEqual(point['both_air_limit_C']+junctions.max()-70,97)
                    if beta>0:
                        room=point['fin_only_air_limit_C']-70
                        extra=np.linalg.solve(f+beta*r,-beta*room*np.ones(2))
                        self.assertAlmostEqual((junctions-(r@extra)[[0,1,1,1]]).max(),97)
                    else:self.assertIsNone(point['fin_only_air_limit_C'])

    def test_limits(self):
        for model in self.cases.values():
            d=model['fine']
            def score(fraction,aim):
                z=hybrid.matrix(d['wall']['pair_K_W'])
                f=hybrid.matrix(d['fin_K_W'])
                coeff=hybrid.terms(z-z@np.linalg.solve(f+fraction*z,fraction*z))
                if aim:
                    return (coeff-self.s.targets[aim]).max()
                return self.s.tabs(coeff,d['tab_addition_K_W']).max()-97
            for suffix,goal in [('97',None),('primary','primary'),('lower','lower_coupling')]:
                minimum=d['minimum_for_'+suffix]
                if minimum is None:self.assertGreater(score(1.,goal),0.)
                else:
                    self.assertAlmostEqual(score(minimum,goal),0.,8)
                    self.assertGreater(score(minimum-1.e-5,goal),0.)
        def item(name):return self.cases[name]['fine']['points'][2]['taps']['120']
        self.assertEqual(item('central')['index'],102)
        self.assertEqual(item('central')['over'],0)
        self.assertEqual(item('resistive')['over'],10)
        self.assertEqual(item('poor_tab')['over'],48)


if __name__=='__main__':unittest.main()
