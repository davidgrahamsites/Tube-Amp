"""Test every coordinate cell across all board bases before coupling temperatures."""
import unittest
from types import SimpleNamespace
import numpy as np
import reverb_pose as pos


class PoseTests(unittest.TestCase):
    def test_wrong_face(self):
        for k in pos.POSES:
            a=pos.pose(k)
            self.assertEqual(a['rigid'],k!='legacy')
            self.assertEqual(a['determinant'],-1. if k=='legacy'else 1.)

    def test_allowable(self):
        for k in ('rear-0','rear-nan','rear-20','rear--1','unknown'):
            self.assertFalse(pos.available(k))

    def test_jr1_and_jr5(self):
        pts=np.array([[21.805,64.5,0.],[47.015,66.,0.]])
        xyz=pos.project(pts,pos.pose('rear-7'))
        np.testing.assert_allclose(xyz,[[9.75,32.805,72.95],[9.75,58.015,74.45]])

    def test_radiation_basis(self):
        for h in [.5,1.,2.]:
            n,m=int(72/h),int(100/h)
            a=np.arange(n*m*2).reshape(2,n,m)
            panel=SimpleNamespace(index=a,h=h,spec={'fill':np.ones((n,m))})
            net=SimpleNamespace(boards={'reverb':panel})
            for key in (*pos.POSES,'rear-7'):
                with pos.orient(key) as record:
                    groups=pos.exchange.arrangement(net,{},8.)
                for side,g in enumerate(groups):
                    self.assertAlmostEqual(g['area'].sum(),7200.)
                    avg=np.average(g['xyz'],weights=g['area'],axis=0)
                    expected=[9.75-side*1.6,54+record['rear_shift_mm'],record['bottom_mm']+36]
                    np.testing.assert_allclose(avg,expected,rtol=0,atol=1.e-9)
                    self.assertEqual(g['normal'],(1-2*side,0,0))


if __name__=='__main__':unittest.main()
