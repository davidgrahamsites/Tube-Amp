"""Independent power and tolerance controls for the 132 V, 220 V and 242 V Drive records."""
import json
from math import sqrt
import unittest

from assess import OUT, PARENT
from home_load import worst
from moments import window
import rail_balance
import input_level


class InputLevel(unittest.TestCase):
    def test_all_three_lines(self):
        d=json.loads((OUT/'current.json').read_text())
        self.assertEqual(d['pending_runs']['pending'],[])
        self.assertEqual(d['summary']['tube_windows'],76)
        self.assertEqual(d['summary']['terminal_current_within_1uA'],76)
        self.assertEqual(len(d['half_clean']),3)
        for line in (132,220,242):
            key=f'half-{line}-64'
            case=d['half_clean'][key]
            raw=json.loads((PARENT/f'evidence/loss-{key}.json').read_text())
            base=json.loads((PARENT/f'evidence/loss-waves-{line}-128.json').read_text())
            self.assertEqual(raw['parent_fixture'],base['fixture'])
            self.assertEqual(2*raw['drive_mVpk'],base['drive_mVpk'])
            self.assertEqual(len(case['windows']),2)
            for half,full,q in zip(raw['windows'],base['windows'],case['windows'],strict=True):
                self.assertEqual(half['end_s'],full['end_s'])
                self.assertEqual(q['end_s'],half['end_s'])
                def standalone(w):
                    v=w['cards']['RLOAD']['rms_V']
                    plates=sum(w['derived'][side+'_plate_W'] for side in ('V5','V6'))
                    feeds=1874*sum(w['cards'][r]['rms_A']**2 for r in ('R41','R42'))
                    return dict(resistor_W=v*v/8,plate_terminal_W=plates,screen_resistor_W=feeds)
                a,b=standalone(half),standalone(full)
                for field,power in a.items():
                    self.assertAlmostEqual(q[field]['half_W'],power,10)
                    self.assertAlmostEqual(q[field]['retained_pct'],100*power/b[field],9)
                self.assertLess(q['screen_terminal_W']['retained_pct'],45)
                self.assertGreater(q['plate_terminal_W']['retained_pct'],89)
                self.assertLess(q['resistor_W']['retained_pct'],29)

    def test_similar_plate_loading_at_220(self):
        case=json.loads((OUT/'current.json').read_text())['half_clean']['half-220-64']
        for label in ('same_grid_windows','windows'):
            for row in case[label]:
                self.assertAlmostEqual(row['plate_terminal_W']['retained_pct'],100,delta=.4)
                self.assertGreater(row['plate_terminal_W']['difference_W'],0)

    def test_reject_changed_level_or_reference(self):
        raw=json.loads((PARENT/'evidence/loss-half-132-64.json').read_text())
        ref=json.loads((PARENT.parent/'revision-b/evidence'/raw['reference']).read_text())
        input_level.check_receipt(raw,ref)
        for field,changed in [('drive_mVpk',raw['drive_mVpk']*2),('filter_feedback_pF',1470),
                              ('parent_fixture',raw['fixture']),('fixture',raw['parent_fixture'])]:
            with self.assertRaises(AssertionError):
                input_level.check_receipt({**raw,field:changed},ref)

    def test_reject_misaligned_pair(self):
        with self.assertRaises(AssertionError):
            input_level.pair(dict(end_s=.8),dict(end_s=.9))


def example():
    source=PARENT/'evidence/loss-drive-132-64.json'
    return json.loads(source.read_text())['windows'][-1]


class Supply(unittest.TestCase):
    def test_power_locations(self):
        raw=example()
        result=rail_balance.reduce(raw,window(raw))
        plate=result['plate_path']
        screen=result['screen_path']
        self.assertAlmostEqual(plate['estimate_W'],76.9704203,6)
        self.assertAlmostEqual(plate['plate_terminal_W'],16.055339,6)
        self.assertAlmostEqual(plate['winding_copper_W'],5.297535,6)
        self.assertLess(plate['missing_correlation_W'],.839)
        self.assertAlmostEqual(screen['screen_terminal_W'],13.262521,6)
        self.assertAlmostEqual(screen['estimate_W'],19.566963,6)
        self.assertAlmostEqual(screen['regulator_input_W'],23.281554,6)
        self.assertLess(abs(result['supply']['shared_screen_rail']['regulator_check_error_W']),1e-6)
        self.assertAlmostEqual(result['load']['rms_V']**2/8,53.658034,6)
        self.assertAlmostEqual(result['load']['other_and_dc_W'],5.907211,6)

    def test_main_tap_wrong_polarity(self):
        raw=example()
        q=window(raw)
        raw['cards']['Dspare']['nodes'].reverse()
        with self.assertRaises(AssertionError):
            rail_balance.reduce(raw,q)

    def test_monitor_load_lost(self):
        raw=example()
        q=window(raw)
        raw['nodes']['fallback_ma']['mean']=0.
        with self.assertRaises(AssertionError):
            rail_balance.reduce(raw,q)

    def test_shared_rail_leak(self):
        raw=example()
        q=window(raw)
        raw['cards']['RleakcanA']['mean_A']=0.
        with self.assertRaises(AssertionError):
            rail_balance.reduce(raw,q)

    def test_covariance_bounds_known_sinusoid(self):
        # A balanced two-level sequence reaches either sign of the correlation bound.
        rv=100.
        ri=.15
        v=[90.,110.]
        rail=rail_balance.rail({'bus':dict(mean=rv,rms=sqrt(10100))},'bus',
                               [dict(mean_A=ri,rms_A=sqrt(.025))],ri)
        for i in ([.1,.2],[.2,.1]):
            exact=sum(a*b for a,b in zip(v,i))/2
            error=abs(exact-rail['estimate_W'])
            self.assertLessEqual(error,rail['missing_correlation_W'])
            self.assertAlmostEqual(error,rail['missing_correlation_W'],8)

    def test_all_archived_windows(self):
        current=json.loads((OUT/'current.json').read_text())
        summary=current['rail_checks']
        self.assertEqual(summary['windows'],current['summary']['windows'])
        self.assertEqual(summary['energy_remainders_within_allowance'],summary['windows'])
        self.assertLess(summary['max_abs_main_current_error_A'],1e-6)
        self.assertLess(summary['max_abs_screen_current_error_A'],1e-6)
        for key in ('drive-132-64','drive-220-128','drive-242-64'):
            rows=current['power_paths'][key]
            self.assertEqual(len(rows),2)
            for result in rows:
                self.assertGreater(result['load']['resistor_W'],result['load']['fundamental_W'])
                self.assertGreater(result['load']['resistor_W'],current['home_load']['project_cap_W'])


class Load(unittest.TestCase):
    def test_ideal_resistance(self):
        self.assertAlmostEqual(worst(6,4,tolerance=0.)['largest_fraction'],1/24)
        self.assertAlmostEqual(worst(5,4,tolerance=0.)['largest_fraction'],1/20)
        self.assertAlmostEqual(worst(6,3,tolerance=0.)['largest_fraction'],4/57)

    def test_endpoint_network(self):
        # Put 1 A into the parallel combination at the analytical worst allocation.
        for branches,series in ((6,4),(5,4),(6,3)):
            out=worst(branches,series)
            r=12.6+11.4*(series-1)
            other=50.4/(branches-1)
            i=other/(other+r)
            power=i*i*r+(1-i)**2*other
            self.assertAlmostEqual(power,out['corresponding_load_ohm'])
            self.assertAlmostEqual(12.6*i*i/power,out['largest_fraction'])

    def test_hottest_bank(self):
        cases=json.loads((OUT/'current.json').read_text())['home_load']['cases']
        case=cases['drive-132-64']
        p=case['fixed_total_worst_W']
        self.assertLess(p['intact'],case['loose_bound_W'])
        self.assertLess(case['loose_bound_W'],3)
        self.assertGreater(p['one_open'],3)
        self.assertGreater(p['one_short'],4)
        self.assertGreater(case['short_nominal_at_fixed_voltage_W'],3)
        self.assertGreater(case['ratio_to_project_limit'],2)


if __name__=='__main__':
    unittest.main()
