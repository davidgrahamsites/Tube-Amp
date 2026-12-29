"""Numerical controls and wiring mistakes that the EL34 reviewer must reject."""
import copy
import json
import unittest
import numpy as np
import branch_guard
import charge_guard

from assess import OUT, PARENT, REV, compare, pulse_windows, socket_meter
import moments
import terminals
import stress


def raw_window():
    file = PARENT/'evidence/loss-drive-220-64.json'
    return json.loads(file.read_text())['windows'][-1]


class Archive(unittest.TestCase):
    def test_mean_current_direction_and_screen_bound(self):
        w = moments.window(raw_window())
        self.assertAlmostEqual(w['V5']['screen_terminal_W'],6.97455281,7)
        self.assertAlmostEqual(w['V6']['screen_terminal_W'],7.12234641,7)
        self.assertLess(w['V6']['covariance_bound_W'],.000025)
        self.assertAlmostEqual(w['current_difference_term_W']+w['weighted_voltage_term_W'],5.42480011,7)
        self.assertGreater(w['V6']['grid_mean_A'],47e-6)
        self.assertLess(w['V6']['grid_drop_V'],-10.45)
        self.assertGreater(w['V5']['limiter_W'],1.47)

    def test_wrong_branch(self):
        w=raw_window()
        w['cards']['DsteerA']['nodes'][0]='el34_sb'
        with self.assertRaises(AssertionError):
            moments.window(w)

    def test_inverted_current(self):
        w=raw_window()
        w['cards']['RPA']['mean_A'] *= -1
        w['cards']['RPA']['mean_V'] *= -1
        with self.assertRaises(AssertionError):
            moments.window(w)

    def test_altered_screen_resistance(self):
        w=raw_window()
        w['cards']['R42']['value']='1800'
        with self.assertRaises(AssertionError):
            moments.window(w)

    def test_wrong_voltage_reference(self):
        w=raw_window()
        w['derived']['V6_screen_feed_W']+=.05
        with self.assertRaises(AssertionError):
            moments.window(w)

    def test_monitor_load_omitted(self):
        w=raw_window()
        w['cards']['Rmon_b_screen_mon']['mean_A']=0.
        with self.assertRaises(AssertionError):
            moments.window(w)

    def test_failed_and_corrected_fault_cases(self):
        d=json.loads((OUT/'review.json').read_text())['comparisons']
        self.assertEqual(d['bias']['over_25W'],20)
        self.assertEqual(d['bias']['contact_40ms_over_25W'],4)
        self.assertLess(d['bias']['assisted_max_W'],17.316)
        self.assertGreater(d['bias']['source_change_only_max_W'],27)
        self.assertGreater(d['pass_short']['feed_W'],20)
        self.assertEqual(d['curves']['low_plate_screen_points'],0)
        self.assertGreater(d['discharge']['early_rebound_V'][0],500)

    def test_invalid_fault_maximum(self):
        d=json.loads((REV/'evidence/screen-limits.json').read_text())['fault']['cases']
        d[0]['feed_W'][0] -= .1
        with self.assertRaises(AssertionError):
            stress.static_fault(d)

    def test_digest_prevents_blind_equality(self):
        data=json.loads((OUT/'review.json').read_text())
        altered=copy.deepcopy(data)
        altered['profiles']['drive-220-64']['fixture']='changed'
        with self.assertRaises(AssertionError):
            compare(data,altered)


class BranchComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records=json.loads((OUT/'review.json').read_text())['comparisons']['branch']

    def test_shared_monitor_does_not_see_the_short(self):
        one,two=self.records['charge']['reference']
        early=self.records['high_screen_trip_V'][0]
        self.assertLess(one['final_monitor_if_no_trip_V'],early)
        self.assertLess(two['final_monitor_if_no_trip_V'],early)
        self.assertLess(two['final_monitor_if_no_trip_V']-one['final_monitor_if_no_trip_V'],.24)
        self.assertNotIn('EL34_SA',self.records['paths']['scheduled'].values())
        single,both=self.records['ambiguous']['fits']
        self.assertAlmostEqual(single['recovered_monitor_V'],both['recovered_monitor_V'])
        self.assertLess(single['steer_V'],both['steer_V'])

    def test_finite_fault(self):
        for row in self.records['partial']:
            self.assertGreater(row['feed_W'],31)
            self.assertGreater(row['fault_W'],16)
            self.assertGreater(row['feed_drop_V'],233)
            self.assertLess(row['pin_V'],141)
        self.assertAlmostEqual(branch_guard.partial_fault(374.44,1726,0.)['feed_W'],81.231352,5)

    def test_hot_drop_extremes(self):
        row=self.records['budget']
        self.assertEqual(row['pair_corners'],4096)
        warm=row['warm_drop_V']
        for case in row['rows']:
            first=case['first_drop_V']
            self.assertAlmostEqual(first**2/float(min(case['resistance_ohm'])),case['power_W'])
            self.assertAlmostEqual(case['min_current_A']**2*max(case['resistance_ohm']),case['power_W'])
            self.assertGreaterEqual(case['frozen_indicated_gap_V'],case['frozen_conservative_gap_V'])
            self.assertEqual(case['indicated_gap_V']>0,case['power_W']>=20)
            self.assertEqual(case['frozen_conservative_gap_V']>0,case['power_W']>=20)
            self.assertLessEqual(case['frozen_indicated_gap_V'],case['indicated_gap_V'])
        self.assertAlmostEqual(branch_guard.indicated_range(warm,[((1.,0.),(1.,0.))])[0],warm)

    def test_fixed_environment_inequalities(self):
        row=self.records['budget']
        saved=row['warm_drop_V']
        for case in row['rows']:
            # A linear load of any nonnegative slope crossing the saved operating point.
            for g in (0.,1e-10,1e-6,.001,.1,1.,1e3):
                for r in np.linspace(*case['resistance_ohm'],41):
                    voltage=r*(saved/1874+g*saved)/(1+r*g)
                    self.assertLessEqual(voltage,case['frozen_peak_V']+1e-10)
                    self.assertLessEqual(voltage/r,case['frozen_current_A']+1e-10)

    def test_overlap_boundary(self):
        from assess import check_residual_monitor as calc
        cases=list(calc.corners())
        limits=self.records['budget']
        for name,edge in limits['edges'].items():
            row=next(r for r in limits['rows'] if r['group']==name)
            r=min(row['resistance_ohm'])
            def lowest(power):
                drop=(power*r)**.5
                # The smallest reading at the source can coincide with the largest pin reading.
                return min(601*(min(calc.adc_for_rail(s,c) for c in cases)-
                                max(calc.adc_for_rail(s-drop,c) for c in cases))
                           for s in (drop,515.))
            gap=lambda w: lowest(w)-row['frozen_indicated_max_V']
            self.assertLess(gap(edge['limiting_W']-.001),0)
            self.assertGreater(gap(edge['limiting_W']+.001),0)
            self.assertGreater(edge['conservative_W'],edge['limiting_W'])

    def test_monitor_charge(self):
        v=self.records['charge']
        self.assertEqual(v['cases'],96)
        one,two=v['reference']
        fixed=charge_guard.exposure(374.44,1874,330e-9,2,0.,149.6983732)
        self.assertAlmostEqual(fixed['seconds_to_saved_peak']*1e3,.283673,5)
        self.assertGreater(one['seconds_to_saved_peak'],two['seconds_to_saved_peak'])
        for row in (one,two,v['max_seconds']):
            self.assertLess(row['feed_J_to_saved_peak'],row['short_J_same_time'])
            self.assertLess(row['monitor_at_crossing_V'],self.records['high_screen_trip_V'][0])
        a=charge_guard.exposure(374.44,1874,330e-9,2,1.7,150.)
        b=charge_guard.exposure(374.44,1874,660e-9,2,1.7,150.)
        self.assertAlmostEqual(2*a['feed_J_to_saved_peak'],b['feed_J_to_saved_peak'])
        self.assertAlmostEqual(2*a['seconds_to_saved_peak'],b['seconds_to_saved_peak'])

    def test_wrong_common_pickup(self):
        w=raw_window()
        w['cards']['Rmonitor']['nodes'][0]='el34_sb'
        with self.assertRaises(AssertionError):
            moments.window(w)


class Trace(unittest.TestCase):
    def test_positive_and_flat_intervals(self):
        q=terminals.fraction(np.array([0.,0.,1.,-3.,1.,2.,0.]))
        np.testing.assert_allclose(q,[0.,1.,.25,.25,1.,1.])

    def test_rc_reference(self):
        socket_meter.self_test()

    def test_partial_step_energy(self):
        # A triangle rising from 0 to 4 W. The first quarter carries 1/16 of its energy.
        dt=np.array([.005])
        p=np.array([0.,4.])
        y=np.array([1.,-3.])
        self.assertAlmostEqual(terminals.share(y,p,dt),1/16)
        self.assertAlmostEqual(terminals.share(-y,p,dt),15/16)
        self.assertAlmostEqual(terminals.share(y[::-1],p[::-1],dt),1/16)
        self.assertAlmostEqual(terminals.share(p*0,p,dt),0)

    def test_observer_boundary(self):
        # A falling ramp reaches the last observed window inside an adaptive time step.
        t=np.array([.69,.79,.81,.9])
        shunt=np.array([.17,.17,0.,0.])
        rows=terminals.observer(t,{'v(sense_a)':shunt,'v(sense_b)':shunt},socket_meter)
        self.assertEqual(len(rows),12)
        for r in rows:
            self.assertGreater(r['peak_last_samples_A'],.145)
            self.assertLessEqual(r['peak_last_samples_A'],r['peak_last_upper_A'])

    def test_constant_conduction(self):
        # Construct an algebraic check with unequal time steps and a known steering current.
        # This is synthetic test input only. It does not represent a completed warm profile.
        t=np.array([.698,.7,.71,.745,.748,.754,.798,.8,.9])
        def fill(v): return np.full_like(t,v)
        a,s,g=250.,250.,-16.
        ia,ig2,ig1=pulse_windows.currents(a,s,g)
        self.assertEqual(ig1,0)
        ik=ia+ig2
        drop=ik/(1/22+1/100000)
        cathode=drop+ik
        diode=.0001
        data={'v(screen_mon)':fill(cathode+s-.65),'v(screen_limited)':fill(cathode+s+1874*(ig2+diode)),
              'v(speaker)':fill(0.), 'v(bias_grid)':fill(cathode+g)}
        for side in 'ab':
            for name,value in [('k_'+side,cathode),('sense_'+side,ik),('ot_p'+side,a+cathode),
                ('el34_s'+side,s+cathode),('el34_g'+side,g+cathode),('p'+side+'_w',cathode+a+ia*90.52235),
                ('grid_'+side+'_feed',g+cathode),('pi_p'+('1'if side=='a'else'2'),200.)]:
                data['v('+name+')']=fill(value)
            data['@dsteer'+side+'[id]']=fill(diode)
        leg=dict(covariance_bound_W=1e-12,screen_terminal_W=s*ig2,feed_proxy_W=s*(ig2+diode),
                 plate_terminal_W=a*ia,diode_W=.65*diode,limiter_W=drop*drop/22)
        points=2+int(np.sum((t>.8-.1)&(t<.8)))
        check=dict(V5=leg,V6=leg,end_s=.8,samples=points,total_endpoint_W=0.)
        result=terminals.segment(t,data,check,pulse_windows.currents)
        self.assertAlmostEqual(result['plate_difference_W'],0.)
        self.assertAlmostEqual(result['V6']['screen_conduction_W'],s*ig2)
        self.assertAlmostEqual(result['V6']['screen_steering_W'],s*diode)
        self.assertLess(max(map(abs,result['V5']['pin_mean_residual_A'].values())),1e-12)
        data['@dsteera[id]']*=2
        with self.assertRaises(AssertionError):
            terminals.segment(t,data,check,pulse_windows.currents)


if __name__=='__main__':
    unittest.main()
