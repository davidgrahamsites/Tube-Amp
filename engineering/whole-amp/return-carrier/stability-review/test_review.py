"""Offline numerical checks for the retained comparison, including failure cases."""
import math
from itertools import product
import unittest
import numpy as np
import board
from analysis import metrics, step

DATA=board.read(board.HERE/'evidence/results.json')
EXTRA=board.read(board.HERE/'evidence/controls.json')


class ReturnReview(unittest.TestCase):
    def test_identity(self):
        p=board.board()
        for ref in ['C4','C5','C6']:
            self.assertEqual(board.ports(p,ref),['SUM_LP','EQ_OUT'])
        for ref in ['C7','C8','C9']:
            self.assertEqual(board.ports(p,ref),['LP_IN','EQMID'])
        self.assertEqual(board.ports(p,'R17'),['MID_RAW','BIAS5'])
        self.assertEqual(DATA['TI']['sha256'], EXTRA['TI_sha256'])
        self.assertEqual(board.shunts(p),DATA['method']['area_pF'])
        for item in (DATA,EXTRA):
            self.assertTrue(item['hold'] and not item['release'])
            for k,v in item['files'].items():
                self.assertEqual(board.digest(board.WHOLE/k),v,k)

    def test_crossing(self):
        f=np.geomspace(1e-3,1e3,601)
        # Three equal poles. At sqrt(3) rad/s each pole has -60 degrees.
        m=metrics(f,8/(1+1j*f)**3)
        hz,pm=m['unity_Hz_PM_deg'][0]
        self.assertAlmostEqual(hz,math.sqrt(3),delta=.001)
        self.assertAlmostEqual(pm,0,delta=.01)
        self.assertAlmostEqual(m['minimum_gain_dB'],0,delta=.01)
        self.assertFalse(m['passed'])
        self.assertIsNone(metrics(f,10/(1+1j*f))['minimum_gain_dB'])

    def test_settle(self):
        t=np.linspace(0,161e-6,16101)
        v=.01*(1-np.exp(-np.maximum(0,t-1e-6)/1e-6))
        m=step(t,v)
        self.assertTrue(m['passed'])
        self.assertAlmostEqual(m['settle_us'],math.log(100),delta=.011)
        self.assertFalse(step(t,v*.9)['passed'])

    def test_cases(self):
        keys=['variant','unit','VA_V','heavy','source_ohm']
        expected=set(product(('G','feedback'),'AB',(11.451,15.75),(False,True),(100,1000000)))
        self.assertEqual({tuple(r[k] for k in keys) for r in DATA['rows']},expected)
        self.assertEqual(len(DATA['rows']),32)
        for r in DATA['rows']:
            self.assertEqual(r['loop']['passed'],r['unit']=='A' or r['variant']=='feedback')
            self.assertTrue(r['step']['passed'])
            self.assertLess(abs(r['bias_V']['eqmid']-r['VP_V']/2),.001)
            self.assertLess(r['max_DC_probe_shift_V'],1e-7)
            self.assertGreater(r['step']['points'],4000)
            self.assertEqual(len(r['loop']['unity_Hz_PM_deg']),1)

    def test_controls(self):
        self.assertEqual(len(EXTRA['idle']),8)
        self.assertEqual(len(EXTRA['feedback_B_low_tolerance']),32)
        self.assertTrue(all(m['loop']['passed'] for m in EXTRA['feedback_B_low_tolerance']))
        self.assertEqual(len(DATA['audio']),8)
        self.assertTrue(all(x['points']==301 for x in DATA['audio']))
        self.assertTrue(all(x['max_abs_dB']<.01 for x in DATA['audio']))
        for x in EXTRA['idle']:
            self.assertLess(abs(x['delta']['VA_A']),1e-7)
            self.assertLess(abs(x['delta']['EQMID_V']),1e-6)

    def test_repeatability(self):
        self.assertEqual(len(DATA['checks']),4)
        for c in DATA['checks']:
            r=next(r for r in DATA['rows'] if all(c[k]==r[k] for k in
                ('variant','unit','VA_V','VP_V','heavy','source_ohm')))
            for key in ['minimum_phase_deg','minimum_gain_dB']:
                self.assertAlmostEqual(c['fine'][key],r['loop'][key],delta=.03)
                y=EXTRA['Y_matrix'][c['variant']+c['unit']]
                self.assertLess(y['max_fraction'],1e-7)
                self.assertAlmostEqual(y['loop'][key],r['loop'][key],delta=.001)
                if c['unit']=='B':
                    self.assertAlmostEqual(c['inverse_pin'][key],r['loop'][key],delta=.01)
                else:
                    # Pin 2 alone leaves the positive feedback path intact. Reject this break.
                    self.assertFalse(c['inverse_pin']['passed'])
                    self.assertEqual(len(c['inverse_pin']['negative_real_Hz_GM_dB']),2)
            self.assertAlmostEqual(c['step_10ns']['peak_mV'],r['step']['peak_mV'],delta=.05)
            self.assertAlmostEqual(c['step_10ns']['settle_us'],r['step']['settle_us'],delta=.1)


if __name__=='__main__':
    unittest.main()

