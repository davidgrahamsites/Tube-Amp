"""Independent arithmetic, polarity, timing and source checks for the held trial."""
import json
from pathlib import Path
import unittest
import paths as p

ROOT=Path(__file__).resolve().parent
DATA=json.loads((ROOT/'results.json').read_text())
CASE=DATA['priority']
STEPS=DATA['numerical']['4800']


class SwitchChecks(unittest.TestCase):
    def test_hold(self):
        for k in ('release','operation_authorized','order','hardware_verified','design_accepted'):
            self.assertIs(DATA[k],False)
        self.assertEqual(DATA['board']['order_code'],'TPA3128D2DAPR')
        self.assertEqual(len(DATA['exact_sources']),16)
        self.assertGreater(DATA['old_trial']['mute']['min_end_sink_V'],.3)

    def test_strict_resistance(self):
        self.assertEqual(DATA['limits']['ground_current_uA'],3.)
        self.assertGreater(DATA['limits']['required_V_ms'],10.)
        self.assertGreater(DATA['limits']['minimum_static_pull_high_ohm'],
                           DATA['limits']['maximum_static_pull_low_ohm'])
        self.assertGreater(p.POS*.99,1e5)

    def test_dc(self):
        for key,r in {'mode':34800.,'sdz':1./(1/43200.+1/145200.),'mute':39910.}.items():
            k=CASE['pin_loads'][key]
            feed=1/(102000.*1.01)
            u=(14.*feed-55e-6)/(feed+1/(r*.99)+1e-7)
            self.assertAlmostEqual(u,k['min_high_V'])
            self.assertGreater(u,2.)
            self.assertLess(k['low_V'],.8)
            sen=CASE['detectors'][key]
            self.assertGreater(sen['min_high_V'],DATA['reference']['high_trip_V'])
            self.assertLess(sen['low_V'],DATA['reference']['low_trip_V'])
            self.assertGreater(sen['min_trip_V'],DATA['reference']['sustain_V'])

    def test_decay(self):
        # Solve the branch equation directly from the stated gate limit.
        dt=5e-10
        current=55e-6+5e-12*315000.+.25/(102000.*.99)
        row=DATA['simple_loss']['mode']
        v=row['start_V']
        for _ in range(round(row['available_us']*1e-6/dt)):
            v+=dt*(current-min(v/1500.,.001))/2.5e-9
        self.assertLess(abs(v+75e-12/2e-9-row['max_end_V']),.0001)
        self.assertLess(row['max_end_V'],.3)
        self.assertGreater(row['min_end_V'],-.3)
        self.assertGreater(STEPS['single']['late_gate']['peak_V'],.6)
        self.assertGreater(STEPS['single']['weak_sink']['end_V'],.3)

    def test_pretrip(self):
        # Compare a numerical rail and cap ramp with the independent MUTE bound.
        m=CASE['mute_fall']
        dt=m['elapsed_us']*1e-6/10000
        for r in (39910.*.99,39910.*1.01):
            for b in (102000.*.99,102000.*1.01):
                for cap in (2e-9,2.5e-9):
                    v=(15.95/b+55e-6)/(1/b+1/r)
                    for j in range(10000):
                        src=15.95-315000.*j*dt
                        v+=dt*((src-v)/b-v/r+55e-6)/cap
                    self.assertLess(v+(150e-12+5e-12*15.75)/cap,m['activation_high_V'])
        for k in ('mute_fall','sdz_fall'):
            self.assertGreater(CASE[k]['min_headroom_mV'],0.)
        self.assertGreater(CASE['mute_fall']['activation_excess_V'],CASE['mute_fall']['end_high_V'])

    def test_order(self):
        a=STEPS['pairs']
        self.assertGreater(a['three_order']['definite_play_us'],1.9)
        self.assertGreater(a['priority_slow_upper']['mute_overrail_V'],1.)
        self.assertLess(a['priority_slow_upper']['mute_end_V'],.3)
        self.assertLess(a['priority_fast_upper']['mute_overrail_V'],.05)
        self.assertGreater(a['priority_fast_order']['mute_guard_us'],.7)
        self.assertGreater(a['priority_fast_order']['max_slew_V_ms'],1000.)
        self.assertLess(a['one_lost_order']['mute_guard_us'],0.)
        self.assertLess(a['extra_delay_order']['mute_guard_us'],0.)
        for case,row in a.items():
            prev=DATA['numerical']['2400']['pairs'][case]
            self.assertLess(abs(row['mute_guard_us']-prev['mute_guard_us']),.08)
            self.assertLess(abs(row['mute_overrail_V']-prev['mute_overrail_V']),.03)
            self.assertLess(row['aux_overrail_V'],.2)
            self.assertLess(row['commands_overrail_V'],.2)

    def test_thermal(self):
        w=CASE['dc']
        self.assertAlmostEqual(w['low_fault_mW']-w['open_fault_mW'],15.75**2/99.)
        self.assertLess(w['resistor_peak_mW'],w['rt_mW_85C'])
        self.assertLess(w['fet_load_line_mW'],w['jfet_mW_85C'])
        self.assertLess(w['output_peak_mA'],4.)
        self.assertEqual(w['bulk_nominal_A'],63.)


if __name__=='__main__':unittest.main()
