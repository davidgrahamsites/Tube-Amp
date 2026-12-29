"""Numerical controls and rejection tests. All bench inputs here are synthetic."""
import unittest
import numpy as np
from check_capture import analyze
from signals import lines, harmonic_metrics, weighted_power
from response import convolve


class SignalChecks(unittest.TestCase):
    def setUp(self):
        self.t = np.arange(480)/48000
        self.x = .1 + np.sin(2*np.pi*1000*self.t)
        self.y = .05 + 2*np.sin(2*np.pi*1000*self.t-np.pi/4)
        self.conditions = dict(fs=48000,tone=1000,last=10,band=19000,calibration='synthetic',filtering='synthetic')

    def csv(self,paired=False):
        header = 'time_s,input_V,output_V' if paired else 'time_s,signal_V'
        vals = (self.t,self.x,self.y) if paired else (self.t,self.x)
        return (header+'\n'+'\n'.join(','.join(map(str,row)) for row in zip(*vals,strict=True))).encode()

    def test_even_dc_nyquist(self):
        s=lines(2+(-1.)**np.arange(32))
        self.assertEqual((s[0],s[-1]),(2,1))

    def test_odd_final_bin(self):
        self.assertAlmostEqual(lines(np.cos(2*np.pi*5*np.arange(11)/11))[-1], np.sqrt(.5))

    def test_10_percent_harmonic(self):
        m=harmonic_metrics(self.x+.1*np.cos(2*np.pi*3000*self.t),48000,1000,3)
        self.assertAlmostEqual(m['THD_pct'],10)

    def test_single_capture_no_phase(self):
        r=analyze(self.csv(),**self.conditions)
        self.assertNotIn('phase_out_minus_in_deg',r)
        self.assertAlmostEqual(r['metrics']['signal']['AC_rms'],np.sqrt(.5))
        self.assertAlmostEqual(r['metrics']['signal']['DC'],.1)

    def test_paired_phase(self):
        r=analyze(self.csv(True),simultaneous=True,**self.conditions)
        self.assertAlmostEqual(r['phase_out_minus_in_deg'],-45)
        self.assertAlmostEqual(r['gain_V_per_V'],2)

    def test_unconfirmed_pair(self):
        with self.assertRaises(ValueError):
            analyze(self.csv(True),**self.conditions)

    def test_nonuniform(self):
        self.t[200]+=.2/48000
        with self.assertRaises(ValueError):
            analyze(self.csv(),**self.conditions)

    def test_missing_evidence_and_nyquist(self):
        for fields in [dict(last=24),dict(calibration=' '),dict(filtering=''),dict(band=9000),
                       dict(fs=49000),dict(tone=1001),dict(band=24000)]:
            with self.subTest(fields=fields),self.assertRaises(ValueError):
                analyze(self.csv(),**(self.conditions|fields))

    def test_invalid_frames(self):
        for source in [b'',b'\x89PNG',b'time_s,raw_code\n0,5\n1,8',b'time_s,signal_V\n0,nan\n1,2']:
            with self.subTest(source=source),self.assertRaises(ValueError):
                analyze(source,**self.conditions)

    def test_non_monotonic(self):
        with self.assertRaises(ValueError):
            weighted_power([0,1,1],[2,2,3])

    def test_no_fundamental(self):
        with self.assertRaises(ValueError):
            harmonic_metrics(np.zeros(480),48000,1000,7)

    def test_full_tail(self):
        a=np.arange(31.)-14
        b=np.array([0,0,1,0,-.25,.5])
        np.testing.assert_allclose(convolve(a,b),np.convolve(a,b),atol=1e-12)


if __name__ == '__main__':
    unittest.main()
