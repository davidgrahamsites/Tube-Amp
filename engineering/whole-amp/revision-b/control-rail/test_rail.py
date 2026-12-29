"""Independent charge, endpoint, resistor, noise and edge comparisons."""
from math import sqrt,exp,pi
import unittest
import numpy as np
import analog
import cut
import paths
import pulses
from inputs import D,read


class RailTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=read(D/'evidence.json')

    def test_source(self):
        q=self.doc
        self.assertFalse(any(q[k] for k in ('release','hardware_verified','operation_authorized','order')))
        self.assertFalse(q['supply']['board_source_qualified'])
        self.assertEqual(q['carrier']['board_files'],14)
        self.assertEqual(q['supply']['history']['reading']['output'],'Off')
        self.assertGreater(q['leads']['drill_area_mm2'],q['leads']['lead_mm2'])
        self.assertEqual(q['carrier']['native_J2']['drill_mm'],1.15)
        self.assertIsNone(q['carrier']['native_J2']['minimum_finished_hole_mm'])
        self.assertGreater(q['leads']['solid_reserve_mm'],0.)
        self.assertLess(q['leads']['stranded_reserve_mm'],0.)
        self.assertFalse(q['leads']['finished_fit_verified'])
        self.assertTrue(q['carrier']['supply']['pad_only'])

    def test_reduction(self):
        # Independently refer both bulk branches to J2 or the U2 group.
        for label in ('nominal','thin'):
            r=paths.matrix(label)
            for val in (0.,.061,.122):
                x=paths.reduce_pair(r,val)
                for sink,h in [('J2_mohm',np.array([[1,0,-1],[0,1,-1]])),
                               ('U2_mohm',np.eye(3)[:2])]:
                    z=h@r@h.T+val*np.eye(2)
                    p=np.linalg.solve(z,np.ones(2))
                    self.assertAlmostEqual(x[sink],1000/p.sum(),places=9)
                    if sink=='U2_mohm':
                        self.assertAlmostEqual(x['initial_C21_fraction'],p[0]/p.sum(),places=11)

    def test_analytic_sliding_charge(self):
        # i(t)=1-(t-1)² over [0,2]. A width of 0.6 maximizes at the center.
        t=np.array([0.,.3,1.11,1.91,2.])
        a,b=t[:-1],np.diff(t)
        r=pulses.spans(t,1-(a-1)**2,2*b*(1-a),-b*b,.6)
        self.assertAlmostEqual(r['net_uC'][1]*1e-6,.6-2*.3**3/3,places=11)
        self.assertAlmostEqual(r['net_uC'][0]*1e-6,.6**2-.6**3/3,places=11)
        self.assertAlmostEqual(r['mean_A'],2/3,places=11)
        self.assertAlmostEqual(r['max_A'],1.)

    def test_archived(self):
        q=self.doc
        self.assertEqual(len(q['pulses']),8)
        self.assertEqual(len(set(a['trace']for a in q['pulses'])),8)
        self.assertAlmostEqual(q['budget']['pulse_50us_uC'],4.53140527416,places=8)
        for m in q['pulses']:
            self.assertTrue(m['net_uC'][0]<=50*m['mean_A']<=m['net_uC'][1]<m['shorter_max_uC'])
            self.assertTrue(m['min_A']<0<m['max_A'])
        for k in q['high'].values():
            # Two levels, one on 20% of the record, minimize variance for a fixed submean.
            top,mean=k['max_segment_A'],k['mean_A']
            rest=(mean-.2*top)/.8
            sd=sqrt(.2*(top-mean)**2+.8*(rest-mean)**2)
            self.assertAlmostEqual(sd,k['rail_ac_rms_A'],places=9)
        self.assertTrue(q['budget']['C21_open']['active_le_50us_plus_R_mV']>180.)

    def test_control_bounds(self):
        s=cut.closed()
        self.assertLess(s['nominal']['pin_V_ms'],10.)
        self.assertLess(s['nominal']['sdz_max_V'],.8)
        self.assertGreater(s['nominal']['absolute_margin_V'],.13)
        for k in ('higher_current','less_local'):self.assertGreater(s[k]['pin_V_ms'],10.)
        self.assertAlmostEqual(cut.guard(s['current_for_slope_mA']/1000)['pin_V_ms'],10.)
        self.assertGreater(s['stop']['original'][0]['mute_V'],.3)
        self.assertLess(s['additional_edges'][0]['slope_V_ms'],10.)
        self.assertGreater(s['additional_edges'][1]['slope_V_ms'],10.)
        self.assertLess(s['stop']['original'][1]['open_J4_lower_V'],-.3)
        self.assertGreater(min(s['stop']['exceed_at_source_50uA_V'].values()),.8)

    def test_local_discharge(self):
        # Two-capacitor circuit with a step to 3 mA. Check charge and physical pin rate.
        c,b,r,i=cut.CL,cut.CB,cut.SERIES,cut.I
        tau=r*c*b/(b+c)
        x=np.linspace(0,100*tau,3001)
        d=i*tau/c*(-np.expm1(-x/tau))
        u=(b*d+i*x)/(b+c)
        v=u-d
        np.testing.assert_allclose(c*u+b*v,i*x,atol=1.e-15)
        self.assertLess(np.max(d),i*r)
        self.assertLess(np.max(abs(np.diff(u)/np.diff(x))),i/c)
        self.assertLess(np.max(abs(np.diff(v)/np.diff(x))),i/b)

    def test_midpoint(self):
        # Trapezoid the uncoupled R1, R2, C2 equation up to the predicted crossing.
        for rate in (25,625,315000):
            z=analog.mid(rate)
            dt=z['at_ms']*1e-3/32768
            m=7.875
            f=dt/(2*.517)
            for j in range(32768):
                target=7.875-rate*dt*(j+.5)/2
                m=(m*(1-f)+2*f*target)/(1+f)
            self.assertAlmostEqual(m-z['rail_V'],.5,places=7)
        self.assertIsNone(analog.mid(.6))

    def test_coupling(self):
        # Integrate the capacitor difference voltage, not the receiving pin.
        for k in analog.analog()['C10_fall']:
            tau=k['tau_ms']*1e-3
            dur=k['edge_ms']*1e-3
            n=8192
            a=dur/(n*tau)
            vc=7.875-3.
            for j in range(n):
                src=7.875*(1-(j+.5)/n)
                vc=(vc*(1-a/2)+a*(src-k['post_bias_V']))/(1+a/2)
            self.assertAlmostEqual(-vc,-.3,places=6)

    def test_closed_loop_noise(self):
        # Eliminate SUM_LP and DIV algebraically. Integrate the squared transfer independently.
        s=2j*pi*np.linspace(20.,20000.,16385)
        a=5100.
        b=1/(43200+1/(s*2.2e-6))
        g=s*784e-12*10000
        k=g*(1+5490*(1/10000+s*1200e-12))
        q=g*(1/10000+s*1200e-12)
        y=((b+1/a)*k+1/a+q)/((b+1/a)*(1+k)+q)
        gain=y*(s*.09)/(1+s*.09)
        power=np.trapezoid(abs(gain)**2,s.imag/(2*pi))
        self.assertAlmostEqual(power,analog.noise()['weighted_band_Hz'],places=3)


if __name__=='__main__':unittest.main()
