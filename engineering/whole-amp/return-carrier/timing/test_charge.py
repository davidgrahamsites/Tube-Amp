"""Independent plate, discrete mode, reciprocity, sign and geometry checks."""
import unittest
import numpy as np
import copper as c
from charge import EPS0,Medium,operator,solve
from matrix import CASES


class Checks(unittest.TestCase):
    def test_plate(self):
        for er,mask,h,n in ((4.5,0.,.05,2),(4.,.01,.1,4),(5.,.01,.03,1)):
            a=np.ones((25,31),int)
            m=Medium(er=er,steps=n,cap=mask,coating_er=3.3)
            q,r=solve(a,h,m,1,1)
            expected=EPS0*er*a.size*h*h/.2
            self.assertAlmostEqual(q[1],expected,11)
            self.assertAlmostEqual(r['plane_pF'],expected,11)

    def test_sinusoid(self):
        m=Medium(foil=0.,above=.37,er=4.7,gap=.21)
        nz,apply=operator((17,26),.1,m)
        self.assertEqual(nz,1)
        v=np.cos(np.arange(.5,26,1.)*np.pi*3/26)*np.cos(np.arange(.5,17,1.)[:,None]*np.pi/17)
        k=20*np.hypot(np.sin(3*np.pi/52),np.sin(np.pi/34))
        y=k*(4.7/np.tanh(.21*k)+np.tanh(.37*k))
        np.testing.assert_allclose(apply(v[None])[0],y*v,rtol=1e-11,atol=1.e-12)

    def test_vertical_flux(self):
        for n in (1,2,4):
            m=Medium(steps=n)
            _,apply=operator((22,14),.05,m)
            v=np.linspace(1.,0.,n+1)[:,None,None]*np.ones((1,22,14))
            q=apply(v)
            ref=np.zeros_like(v)
            ref[0]=4.5/.2+1/.07
            ref[-1]=-1/.07
            np.testing.assert_allclose(q,ref,atol=1e-12)

    def test_swap(self):
        a=np.zeros((31,29),int)
        a[4:18,4:9]=1
        a[9:26,11:19]=2
        m=Medium(cap=.01,coating_er=3.3)
        q1,r1=solve(a,.04,m,1,2)
        q2,r2=solve(a,.04,m,2,2)
        self.assertLess(q1[2],0.)
        self.assertAlmostEqual(q1[2],q2[1],10)
        self.assertGreater(q2[2],q1[1])
        self.assertGreater(r2['plane_pF'],r1['plane_pF'])
        q3,_=solve(a.T,.04,m,1,2)
        np.testing.assert_allclose(q3,q1,atol=1.e-11)

    def test_board(self):
        s=c.extract()
        for key,(pitch,shift,m,large) in CASES.items():
            a,r=c.grid(s,pitch,shift,large)
            self.assertTrue(r['plane_covers_window'])
            for k in c.PORTS:
                self.assertLess(abs(r['port_area_mm2'][k]-r['raster_mm2'][k]),.35 if pitch==.1 else .22)
            self.assertGreaterEqual(len(np.unique(a)),9)
        self.assertAlmostEqual(s[0]['LP_IN'].area,8.3577118,6)


if __name__=='__main__':
    unittest.main()
