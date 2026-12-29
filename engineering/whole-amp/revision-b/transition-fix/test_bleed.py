"""Challenge the passive network, the ramp solution and the proposed clamp assumptions."""
import unittest as u
from math import pi,exp
import numpy as np
import bleed as b
import bleed_record as r


class Check(u.TestCase):
    def test_sources(self):
        q=r.results()
        self.assertTrue(r.close(q,r.read(r.OUT)))
        self.assertFalse(q['release'] or q['hardware_verified'] or q['operation_authorized'])
        self.assertLess(q['combined_remaining_uA'],5.)
        self.assertFalse(q['parts']['checkout'])

    def test_bias(self):
        self.assertTrue(np.allclose(b.solve(),3.))
        self.assertAlmostEqual(b.solve(rb=1e-6,supply=0)[0],3.*100/148.,8)
        self.assertAlmostEqual(b.solve(rb=1e-6,supply=0)[1],3.*100/172.,8)
        self.assertGreater(abs(b.dc()['worst']['diff_mV']),16.)
        self.assertLess(b.mu()['ground_down_no_load_V'],-.3)
        self.assertLess(b.mu()['cell_V'][1],6.3)

    def test_differential(self):
        # For matched legs the source node impedance cancels from the differential solution.
        for f in [20,1000,20000]:
            z=1/(1/60e3+1/100e3)
            x,y,_=b.solve(hz=f,input_ohm=(60e3,60e3))
            ideal=z/(b.RS+z+1/(2j*pi*f*b.CF))
            self.assertAlmostEqual(x-y,ideal,12)
            a,c,_=b.solve(hz=f,input_ohm=(60e3,60e3),rt=2200,rb=550)
            self.assertAlmostEqual(x-y,a-c,12)

    def test_trim(self):
        q=b.evaluate()
        self.assertLess(max(q['gain'][k]['trimmed_error_pct'][0]for k in range(3)),-.45)
        self.assertAlmostEqual(q['balanced_at_nominal'][1]['ratio'][0],1.,12)
        self.assertGreater(q['balanced_at_nominal'][0]['trimmed_error_pct'][0],.08)
        self.assertLess(q['balanced_at_nominal'][2]['trimmed_error_pct'][0],-.03)

    def test_ramp(self):
        q=b.abrupt()
        self.assertLess(q['ramp_50us_pin_V'],-4.8)
        self.assertLess(q['cross_ideal_V'],-.3)
        for t,z in [(0.,q['ideal']['max_return_ohm']),(50e-6,q['ramp_50us_limit_ohm'])]:
            # Exact RC relaxation for 1024 identical midpoint input steps.
            n=1024
            a=exp(-t/n/(1.65e-6*(b.RMIN+z)))
            frac=z/(z+b.RMIN)
            p=0.
            for _ in range(n):p=p*a+b.DELTA/n*frac
            self.assertAlmostEqual(3.-p*a**.5,-.3,8)
        self.assertLess(q['max_trim_ratio']*q['transfer_at1k'],.65)

    def test_clamp(self):
        q=b.evaluate()
        self.assertGreater(q['alternate']['margin_V'],0.)
        self.assertGreater(q['alternate']['current_limit_required_mA'],10.)
        self.assertLess(q['alternate']['thermal_peak_mW'],85.)
        for k in ['sink','uncharged','small','longer']:self.assertLess(q[k]['margin_V'],0.)
        self.assertAlmostEqual(b.guard(load_uA=q['alternate']['max_extra_uA'])['margin_V'],0.)


if __name__=='__main__':u.main()
