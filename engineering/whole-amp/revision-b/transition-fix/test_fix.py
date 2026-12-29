"""Offline cross-checks. The test harness never invokes the circuit solver."""
import unittest as u
import math
import numpy as np
import edge,park,check,inputs,front


class Transfer(u.TestCase):
    def test_contract(self):
        q=check.records()
        self.assertTrue(check.same(q,inputs.read(check.DEST)))
        self.assertFalse(any(q[k]for k in ['release','hardware_verified','operation_authorized','order']))
        self.assertEqual(q['signals']['verified_DC_start_transients'],18)
        self.assertEqual(q['carrier']['proposed']['R19'],['AC_N','LINN'])

    def test_contact(self):
        q=park.midpoint()
        self.assertGreater(q['max_bias6_V'],.05)
        self.assertLess(q['max_bias8_V'],.05)
        self.assertAlmostEqual((.05-q['bias_floor_V'])*
            math.exp(q['bias_target_s']/q['range_s'][1])+q['bias_floor_V'],8.1)
        self.assertGreater(q['switch_closed_max_uA'],720.)

    def test_symmetric_limit(self):
        self.assertAlmostEqual(edge.swing(.4,.4,.4),1/math.e)
        q=edge.evaluate()
        for k in ['up','down']:
            d=q['sweeps'][k]
            self.assertEqual(d['screened'],64)
            self.assertLess(d['largest']['peak_diff_V'],d['bound']['peak_V'])
        self.assertLess(q['R_target_ohm'],205e3)
        self.assertGreater(q['oversize_example']['peak_diff_V']+3.,6.3)
        self.assertLess(q['wrong_step_V'],-.3)

    def test_integrate_independently(self):
        # Exact midpoint source. Midpoint quadrature for the second capacitor.
        for drive in (.409464,1.034):
            pole=72499*1.65e-6
            t=edge.upper(drive,72000.,499.)['peak_s']
            h=t/4096
            u=h*(np.arange(4096)+.5)
            f=h*np.sum(np.exp(-(t-u)/pole-u/drive)/drive)
            self.assertAlmostEqual(edge.swing(t,drive,pole),f,7)

    def test_displacement(self):
        q=edge.evaluate()
        self.assertTrue(0<q['parked']['margin_V']<.06)
        self.assertLess(q['oversize_charge']['margin_V'],0.)
        self.assertLess(q['late_swing']['margin_V'],0.)
        self.assertAlmostEqual(edge.supply(q['parked']['charge_limit_nC'])['margin_V'],0.)
        self.assertGreater(q['unexpected_mA'],10.)
        self.assertLess(q['parked']['current_mA'],10.)

    def test_rating(self):
        q=edge.evaluate()
        a=q['derating']['90']
        self.assertLess(q['pulses'][4]['peak_mW'],a['mW'])
        self.assertGreater(q['pulses'][5]['peak_mW'],a['mW'])
        self.assertGreater(q['pulses'][6]['peak_mW'],250.)
        self.assertLess(q['added_RC_ms'],1.)
        self.assertLess(q['source_remaining_ohm'],103.)
        for row in q['pulses']:
            self.assertAlmostEqual(row['peak_mW'],row['V']*row['max_mA'])
        p=inputs.market()
        self.assertAlmostEqual(2*p['pad_mm'][0]+p['gap_mm'],p['span_mm'])
        self.assertAlmostEqual(2*p['center_offset_mm'],p['pad_mm'][0]+p['gap_mm'])

    def test_rail(self):
        d=edge.stopped(*inputs.residual())
        self.assertTrue(405<d['after_250uA_each_uA']<415)
        self.assertFalse(d['qualify'])
        self.assertGreater(d['time_3p3V_ms'],20.)

    def test_optical(self):
        p=park.limits()
        self.assertLess(park.limits(leak_nA=50.)['margin_V'],0.)
        self.assertLess(park.limits(charge_pC=120.)['margin_V'],0.)
        self.assertGreater(p['margin_V'],.04)
        x=park.trajectory('up','step')['start_V']
        self.assertAlmostEqual(x[2],x[0]*park.CO/(park.CO+park.CP))
        self.assertAlmostEqual(x[0]*park.CF+(x[0]-x[2])*park.CO,park.CF*7.875,12)
        self.assertGreater(park.offset()['peak_mV'],2.4)

    def test_no_forced_dc(self):
        for key in ['half','light','high']:
            z=front.deck(key,15.,1.35)
            self.assertNotIn(' uic',z.lower())
            self.assertNotIn('.ic ',z.lower())
            self.assertIn('v(xfilter.clamp)=7.5',z)
            self.assertIn('Rmidlimit eqref bias5 10000',z)
            self.assertIn('Cpcb20 pluslp bias5',z)
        q=inputs.read(inputs.D/'trim.json')['dc']
        self.assertFalse(q['bare']['accepted'])
        self.assertFalse(q['startup']['accepted'])
        for k,v in q['hints']['point_V'].items():
            self.assertAlmostEqual(v,q['offset']['point_V'][k],9)


if __name__=='__main__':u.main()
