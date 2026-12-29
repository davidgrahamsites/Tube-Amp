"""Closed-form timing controls. No synthesized profile is added to the equipment records."""
import copy
import json
import unittest
import numpy as np

from assess import OUT
import intervals as win
import quadrature
import refinement
import steering


class Timing(unittest.TestCase):
    def test_stationary_point_inside_sample(self):
        # A triangle with power 2 at t=1. The moving peak is centered on its tip.
        t=np.array([0.,.17,.83,1.,1.07,1.9,2.])
        p=2*(1-abs(t-1))
        out=win.rolling(t,p,.6)
        self.assertAlmostEqual(out['high'],1.7)
        self.assertAlmostEqual(out['high_start_s'],.7)
        self.assertAlmostEqual(out['low'],.6)
        self.assertGreater(out['turns'],0)

    def test_any_duration(self):
        t=np.array([0.,.1,.24,1.,2.])
        p=2*(1-abs(t-1))
        free=win.excess(t,p,1.2,.5)
        self.assertAlmostEqual(free['span_s'],.8)
        self.assertAlmostEqual(free['excess'],.32)
        fixed=win.excess(t,p,1.2,1.)
        self.assertAlmostEqual(fixed['span_s'],1.)
        self.assertAlmostEqual(fixed['excess'],.3)
        self.assertAlmostEqual(fixed['start_s'],.5)
        bounds=win.bracket(t,p,1.2,{1:fixed,2:win.excess(t,p,1.2,1.9)})
        self.assertLessEqual(bounds['long_witness']['floor_s'],1.600001)
        self.assertGreaterEqual(bounds['excluded_at_or_above']['floor_s'],1.6-1e-10)

    def test_irregular_times_and_every_discrete_subinterval(self):
        t=np.array([.0,.005,.015,.018,.04,.061,.062,.082,.093,.1])
        p=np.array([7.,1.,5.,4.,9.,1.,6.,7.,1.,8.])
        query=np.linspace(0,.1,801)
        primitive=win.evaluate(t,p-5.,win.area(t,p-5.),query)
        for width in (0.,.002,.015,.02,.04,.075,.099):
            valid=(query[None,:]-query[:,None])>=width-1e-13
            best=np.max((primitive[None,:]-primitive[:,None])[valid])
            actual=win.excess(t,p,5.,width)
            self.assertLessEqual(best,actual['excess']+1e-12)
            self.assertLess(actual['excess']-best,2.e-5)

    def test_flat_and_clipped_edges(self):
        t=np.array([.702,.715,.717,.735,.738,.741,.783])
        y=np.array([1.,1.,-3.,0.,0.,1.,1.])
        row=win.event(t,y)
        self.assertEqual(row['count'],2)
        self.assertEqual(row['full_pulses'],0)
        self.assertAlmostEqual(row['total_s'],.0135+.045)
        self.assertEqual(win.event(t,np.zeros_like(t))['count'],0)
        self.assertAlmostEqual(win.rolling(t,np.ones_like(t),.081)['high'],1.)
        with self.assertRaises(ValueError):
            win.rolling(t,y,.09)

    def test_resampling_invariance(self):
        t=np.array([.2,.2001,.23,.373,.42,.453,.6])
        y=np.array([-15.,37.,5.,0.,0.,-3.,12.])
        x=np.unique(np.r_[t,np.linspace(.2,.6,1179)])
        z=np.interp(x,t,y)
        self.assertAlmostEqual(win.integral(t,y,.205,.581),win.integral(x,z,.205,.581))
        for width in (.005,.044,.11,.16,.2):
            a,b=win.rolling(t,y,width),win.rolling(x,z,width)
            for key in ('high','low'):
                self.assertAlmostEqual(a[key],b[key],9)
            self.assertAlmostEqual(win.excess(t,y,1.,width)['excess'],win.excess(x,z,1.,width)['excess'],9)

    def test_signed_steering_charge(self):
        r=steering.charges(np.array([.7,.8,.9]),np.array([1.,-1.,3.]))
        self.assertAlmostEqual(r['positive_C'],.025+.1125)
        self.assertAlmostEqual(r['negative_C'],-.025-.0125)
        self.assertAlmostEqual(r['net_C'],.1)


class Integration(unittest.TestCase):
    def test_exact_product(self):
        t=np.array([0.,.008,.1,.29,.31,1.])
        y=quadrature.product(t,3*t+1,1-2*t)
        self.assertAlmostEqual(y['linear_product'],-.5)
        self.assertGreater(abs(y['difference']),.01)

    def test_triangle_harmonics(self):
        t=np.array([0.,.18,.5,.8,1.])
        y=1-4*abs(t-.5)
        result=quadrature.harmonics(t,y,hz=1.,count=5)
        for n,r in enumerate(result,1):
            self.assertAlmostEqual(r,(8/(np.pi*n)**2)**2/16 if n%2 else 0.,12)

    def test_mismatched_grid(self):
        p=json.loads((OUT/'review.json').read_text())['profiles']
        a,b=copy.deepcopy(p['clean-220-64']),copy.deepcopy(p['waves-220-128'])
        self.assertEqual(refinement.compare(a,b)['steps'],[64,128])
        b['fixture']='unrelated'
        with self.assertRaises(AssertionError):
            refinement.compare(a,b)

    def test_queued_names(self):
        waiting=refinement.remaining({})
        self.assertEqual(len(waiting['pending']),3)
        loaded=refinement.remaining(dict.fromkeys(waiting['pending']))
        self.assertEqual(loaded['pending'],[])

    def test_rolling_trace_consistency(self):
        trace=json.loads((OUT/'terminals.json').read_text())['drive-220-128']
        timing=trace['timing']
        for k in ('V5','V6'):
            side=timing[k]
            for suffix in ('plate','screen'):
                field=suffix+'_W'
                high=side['fields'][field]['central_100ms']['high']
                fine=max(w[k][suffix+'_conduction_W'] for w in trace['windows'])
                self.assertGreaterEqual(high,fine-5e-7)
                self.assertLess(abs(high-side['midpoint_check'][field]['max_100ms']),.001)
            for m in trace['monitor']:
                self.assertLess(abs(m['charge_balance_A']),1e-6)
            for key in ('screen_W','plate_W','cathode_A'):
                base=side['fields'][key]['maximum_duration']
                if base:
                    fine=side['midpoint_check'][key]['maximum_duration']
                    delta=abs(fine['long_witness']['floor_s']-base['long_witness']['floor_s'])
                    self.assertLess(delta,5e-6)
        self.assertEqual(timing['V5']['events']['grid_conducting']['count'],0)
        self.assertGreater(timing['V6']['events']['grid_positive']['count'],199)


if __name__=='__main__':
    unittest.main()
