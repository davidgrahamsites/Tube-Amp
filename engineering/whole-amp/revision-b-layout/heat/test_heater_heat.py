"""Independent circuit controls for heater_link and the continuous warm limits."""
from pathlib import Path
import sys
from itertools import product
from random import Random
import unittest
import numpy as np
import heater_wire as w
import heater_profiles as profiles
from heater_profiles import h,read,E,W

sys.path.insert(0,str(W/'tools'))
import check_el34_heater_ballast as prior


class HeaterChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=read(profiles.OUT)
        cls.wire=read(w.OUT)

    def test_nominal_split(self):
        self.assertAlmostEqual(h.equivalent(h.NOMINAL),prior.LOAD,14)
        p=h.branches(6.3,h.NOMINAL)
        self.assertAlmostEqual(p['V5_W'],9.45)
        self.assertAlmostEqual(p['V6_W'],9.45)
        self.assertAlmostEqual(p['pilot_W'],.945)
        self.assertAlmostEqual(p['midpoint_each_W']/4,.02480625)
        self.assertAlmostEqual(p['load_W'],6.3*3.1815)

    def test_old_solver_and_new_paths(self):
        for vs,r,k,wire,b,sw in product((6.,7.5),(.049,.055),(.9,1.,1.1),(0,.02),w.BALLAST,[None,0.,*h.BYPASS]):
            prev=prior.solve(vs,r,prior.LOAD*k,wire,b,sw)
            now=h.measure(vs,r,tuple(j*k for j in h.NOMINAL),wire,b,sw)
            for field,value in prev.items():self.assertAlmostEqual(value,now[field],11)
            self.assertAlmostEqual(now['current_A']*now['winding_V'],now['secondary_out_W'],11)

    def test_kcl_and_continuous_ranges(self):
        rng=Random(384392)
        for q in self.data['rows']:
            top=self.wire['limits_by_profile'][q['path']]
            rs=q['winding']['source_ohm']
            vs=q['original'][-1]['source_V']
            for j in range(200):
                # Solve the two nodes either side of the switched resistor using conductances.
                x=vs*rng.uniform(*h.TOL)
                wire=rng.uniform(1.e-5,w.WIRE)
                b=rng.uniform(*w.BALLAST)
                switch=rng.uniform(*h.BYPASS)
                gain=rng.uniform(*w.GAIN)
                parts=tuple(r*rng.uniform(.9,1.1)for r in h.NOMINAL)
                g_in=1./(wire+rs)
                g_out=sum(1./v for v in parts)
                stable=0
                for sw in [None,switch]:
                    g=1./b+(1./sw if sw else 0.)
                    left,v=np.linalg.solve([[g_in+g,-g],[-g,g+g_out]],[x*g_in,0.])
                    a=v*g_out
                    sensor=(left+wire*a)*gain
                    sol=h.measure(x,rs,parts,wire,b,sw)
                    self.assertAlmostEqual(v,sol['socket_V'],10)
                    self.assertAlmostEqual((left-v)**2/b,sol['ballast_W'],10)
                    if not (sensor>=h.RELEASE if sw is None else sensor<=h.INSERT):continue
                    stable+=1
                    self.assertLessEqual(v,top['socket_high_V']+1.e-9)
                    self.assertGreaterEqual(v,top['socket_low_V']-1.e-9)
                    self.assertLessEqual(a,top['current_A']+1.e-9)
                    self.assertLessEqual((left-v)**2/b,top['ballast_W']+1.e-9)
                    self.assertLessEqual(a*a*wire,top['wire_W']+1.e-9)
                    if sw:self.assertLessEqual((left-v)**2/sw,top['switch_W']+1.e-9)
                self.assertGreater(stable,0)

    def test_threshold_and_bypass_failure(self):
        self.assertTrue(h.enabled('bypass_high',h.INSERT))
        self.assertFalse(h.enabled('bypass_high',h.INSERT+.001))
        self.assertTrue(h.enabled('inserted',h.RELEASE))
        self.assertFalse(h.enabled('inserted',h.RELEASE-.001))
        self.assertFalse(h.enabled('short',6.3))
        s=self.data['summary']['common']
        self.assertGreater(s['stuck_short']['socket_V_max']['value'],h.HIGH)
        self.assertLess(s['stuck_inserted']['socket_V_min']['value'],h.LOW)
        self.assertGreater(self.wire['low_margin_V'],0)
        self.assertGreater(self.wire['high_margin_V'],0)
        self.assertGreater(sum(r['tests']['common']['source_intersections']for r in self.data['rows']),0)

    def test_winding_gate(self):
        states=self.wire['possible_states']
        r=states['loss-waves-235.4-128.json']
        self.assertTrue(r['inserted'])
        self.assertGreater(r['min_bypass_sense_V'],h.INSERT)
        self.assertFalse(r['bypass'])
        self.assertFalse(states['loss-waves-198-128.json']['inserted'])
        self.assertTrue(all(states['loss-quiet-220-64.json'][k] for k in ('inserted','bypass')))

    def test_low_socket_and_wire(self):
        low=self.wire['lowest']
        r,=[v for v in self.data['rows']if v['path']==low]
        src=r['original'][-1]['source_V']*h.TOL[0]
        def calc(wire):
            return h.measure(src,r['winding']['source_ohm'],tuple(.9*x for x in h.NOMINAL),
                             wire,w.BALLAST[1],max(h.BYPASS))['socket_V']
        self.assertAlmostEqual(calc(w.WIRE),self.wire['bound']['socket_low_V'],11)
        self.assertAlmostEqual(calc(self.wire['boundary_ohm']),h.LOW,11)
        self.assertLess(calc(self.wire['boundary_ohm']+.0001),h.LOW)
        bad,=[v for v in self.wire['cable']if v['surface']=='coated'and v['area_mm2']==1.5
              and v['temperature_C']==80 and v['length_m']==.6]
        self.assertTrue(bad['exceeds_without_joints'])
        self.assertIsNone(bad['equal_share_four_mohm'])

    def test_wrong_transformer_feedback(self):
        d=self.data['rows'][0]
        cards=read(E/d['path'])['windows'][-1]['cards']
        ratio=6.782/d['winding']['tap_V']
        lines=[name+' '+' '.join(cards[name]['nodes'])+' '+cards[name]['value'] for name in ('Rprimary','Rh','Rheater')]
        deck='\n'.join(lines+[f'Eh p_heat 0 core 0 {ratio}',f'Fh core 0 Vh {ratio}','Vh p_heat s_h 0'])
        self.assertEqual(d['winding'],profiles.ratios(deck,d['line_V'],cards))
        for bad in [deck.replace('Fh core 0 Vh','Fh 0 core Vh'),deck.replace('Vh 0.', 'Vh 1.'),
                    deck.replace('Rheater heater 0','Rheater s_h 0')]:
            with self.assertRaises(AssertionError):profiles.ratios(bad,d['line_V'],cards)


if __name__=='__main__':unittest.main()
