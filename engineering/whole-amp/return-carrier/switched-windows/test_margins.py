"""Synthetic unit fixtures only. Never store these values as electrical evidence."""
import unittest
import numpy as np
from margins import describe,compare_summary,COUNT


def rows(seq):
    return [dict(value_Vpk=x,real=x,imaginary=0.,margin_V=min(x-1.,3.-x),cycle=j)
            for j,x in enumerate(seq,1)]


class MarginCheck(unittest.TestCase):
    def test_startup_and_first_failure(self):
        v=[0.]*13+[2.]*(COUNT-13)
        v[13]=.99
        v[19]=3.4
        a=describe(rows(v),(1.,3.),376)
        b=a['by_cycle']
        self.assertFalse(a['inside_after_start'])
        self.assertEqual(b['startup']['below'],13)
        self.assertEqual(b['after_start']['inside'],705)
        self.assertEqual(b['early']['below'],1)
        self.assertEqual(b['after_start']['limiting_cycle'],20)
        self.assertEqual(b['after_start']['side'],'high')
        self.assertEqual(b['common']['below'],0)

    def test_carrier_phase(self):
        v=[1.,3.,1.5,2.,2.5]*(COUNT//5)
        v[-1]-=.125
        a=describe(rows(v),(1.,3.),424)
        self.assertTrue(a['inside_after_start'])
        self.assertEqual(a['by_cycle']['last']['minimum_margin_V'],0.)
        self.assertEqual(a['largest_tail_step_V'],.125)
        self.assertEqual(a['tail_step_V'],[0.,0.,0.,0.,-.125])

    def test_reject_incomplete_or_changed(self):
        d=rows([2.]*COUNT)
        with self.assertRaises(AssertionError):describe(d[:-1],(1.,3.),376)
        d[-1]['margin_V']=-1.
        with self.assertRaises(AssertionError):describe(d,(1.,3.),376)

    def test_window_comparison(self):
        d=rows([2.]*COUNT)
        v=[dict(reading=dict(start_cycle=j-4,end_cycle=j,minimum_margin_V=1.,
             levels_Vpk=[2.]*5,watts=dict(output_W=1.)),moments=dict(board_series_W=.1))
             for j in (18,715,720)]
        earlier=[dict(cycle=j,peak_V=2.)for j in (18,719,720)]
        q=compare_summary(d,v,(1.,3.),376,earlier,np.array([2.]*5))
        self.assertEqual(q['output_tail_step_W'],0.)
        self.assertEqual(len(q['averaged_indices']),3)
        v[2]['reading']['levels_Vpk'][2]=2.1
        with self.assertRaises(AssertionError):
            compare_summary(d,v,(1.,3.),376,earlier,np.array([2.]*5))


if __name__=='__main__':
    assert __debug__
    unittest.main()
