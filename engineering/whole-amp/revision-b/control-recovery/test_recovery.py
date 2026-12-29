"""Independent KCL and transient checks. Never refresh sources or operate hardware."""
import json
from math import inf
from itertools import product
from pathlib import Path
import unittest
import electrical as e
import record
import transient as tr

HERE=Path(__file__).resolve().parent


def steady(name,values,supply,switch,probe,pin_out):
    # Solve the original nodes without reducing the contacts to one voltage source.
    a,b,p=values
    y=1/b
    z=1/p+1/probe
    if name=='mode':return (supply*y+pin_out)/(z+y)
    x,w=1/a,1/switch
    source=(w if name=='sdz'else x)*supply
    return (y*source+(x+w+y)*pin_out)/((x+w+y)*(y+z)-y*y)


class Recovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q=json.loads((HERE/'results.json').read_bytes())

    def test_bindings(self):
        self.assertEqual(self.q,json.loads(json.dumps(record.build())))
        self.assertFalse(any(self.q[k] for k in ('order','release','hardware_verified','operation_authorized')))

    def test_static(self):
        for label,case in e.CANDIDATES.items():
            for name in e.NAMES:
                row=self.q['options'][label]['dc'][name]
                high=min(steady(name,k,14.25,33. if name=='sdz' else 1e6,1e7,-58e-6)
                         for k in e.corners(name,case))
                self.assertAlmostEqual(row['high_V'],high)
                if name!='mode':
                    for bias,key in [(13e-6,'low_V'),(58e-6,'forced_V')]:
                        low=max(steady(name,k,15.75,1e6 if name=='sdz' else 33.,inf,bias)
                                for k in e.corners(name,case))
                        self.assertAlmostEqual(row[key],low)
                        self.assertEqual(low>.8,key=='forced_V')
        self.assertLess(e.dc('sdz',e.FEED)['high_V'],2)
        self.assertLess(e.dc('sdz',e.TRIAL,12e-6)['high_V'],2)
        for name in e.NAMES:self.assertGreater(e.dc(name)['high_V'],2.05)

    def test_heat(self):
        row=self.q['options']['trial']['heat']
        for k in ('nominal','high'):
            t=row[k]
            self.assertAlmostEqual(sum(t['R_mW'].values())+t['input_pins_mW'],t['total_mW'])
        self.assertLess(row['high_plus_reverse_mW'],row['broad_mW'])
        self.assertLess(row['broad_with_fault_mW'],58.)
        self.assertGreater(row['high']['total_mW'],self.q['prior_high_mW']['B'])

    def test_signed_faces(self):
        for name in e.NAMES:
            bd=e.barrier(name,150)
            self.assertLess(bd['upper_uA'],57.)
            self.assertLess(bd['lower_uA'],12.)
            for a,b,p in e.corners(name):
                # Check both active boundary conditions at opposing cap allocations.
                w=a*(.24+b*150e-12*315e3)/(a+b)
                if a:
                    self.assertAlmostEqual((w-.24)/b+w/a,150e-12*315e3)
                for side in (+1,-1):
                    cap=175e-12 if side==1 else 30e-12
                    required=315e3*cap+5e-6+(w-.24)/b-.24/p
                    self.assertLessEqual(required,bd['upper_uA' if side==1 else 'lower_uA']*1e-6+1e-14)
        for item in e.floating().values():
            self.assertGreater(min(item['cmd_net_uA'],item['pin_net_uA']),0.)
        self.assertLess(e.floating(leak=12e-6)['J4_open']['pin_net_uA'],0.)

    def test_feedforward_and_breaks(self):
        for pf in (100,150):
            o=e.feedforward(pf)
            self.assertEqual(o['min_high_pF']<o['max_low_pF'],pf==100)
            self.assertEqual(o['at_15pF_high_V']<.3,pf==100)
            self.assertLess(abs(o['at_15pF_low_V']),.3)
        self.assertGreater(e.optimized(0.)['pin150_V'],.3)
        self.assertGreater(e.optimized(2200.)['pin100_V'],.3)
        self.assertGreater(e.released('mute',150)['settled_by_us'],25.)

    def test_integration(self):
        waves=self.q['illustrative_only']
        for pf in ('100','150'):
            example=waves['mute'][pf]
            ref=self.q['passive_divider']['cases']['trial_only'][pf]
            self.assertAlmostEqual(example['no_parts']['high_V'],ref,delta=2e-5)
            self.assertEqual(example['no_parts']['forward_uA'],0.)
            self.assertGreater(example['cold_stress']['high_V'],.30)
            fine=waves['second'][pf]
            self.assertEqual(fine['count'],68)
            for side in ('low_V','high_V'):
                self.assertLess(abs(fine[side]),.24)
                self.assertAlmostEqual(fine[side],waves['first'][pf][side],delta=1e-6)
            self.assertLess(fine['open_start_V'],.76)
            self.assertLess(fine['play_start_V'],.80)
            self.assertLess(fine['wire_excursion_V'],.457)
        equal=max(e.corners('mute',e.EQUAL),key=lambda q:(q[0],-q[1],q[2]))
        orig=tr.wave('mute',equal,100,(False,False),1,'open',2048,False)
        self.assertAlmostEqual(orig['high_V'],.375865536,delta=1e-6)

    def test_open_contact_time(self):
        # Direct two-node integration with the constant adverse input at each release.
        for pf,name in product((100,150),('sdz','mute')):
            sd=name=='sdz'
            reach=e.released(name,pf)['settled_by_us']*1e-6
            cap=pf*1e-12+50e-12
            step=reach/2048
            for a,b,p in e.corners(name):
                u=15.75+.457 if sd else -.457
                v=15.75+.24 if sd else -.24
                for _ in range(2048):
                    i=(15.75-u)/1e6-u/a if sd else (14.25-u)/a-u/1e6
                    j=13e-6 if sd else -58e-6-v/1e7
                    branch=(u-v)/b
                    u+=step*(i-branch)/150e-12
                    v+=step*(j+branch-v/p)/cap
                self.assertTrue(v<.8 if sd else v>2.)

    def test_links(self):
        page=(HERE/'index.html').read_text()
        self.assertEqual(page.count('>102 kΩ</text>'),3)
        self.assertEqual(page.count('r="4.5" fill="#ffbd7a"'),3)
        self.assertEqual(page.count('>34.8 kΩ</text>'),2)
        for code,part in self.q['mainland'].items():
            for token in (code,part['model'],part['url'],str(part['shown_CNY'])):
                self.assertIn(token,page)
        for key in ('2.05562','0.41406','54.556','56.761','0.37587','0.33594','102 kΩ'):
            self.assertIn(key,page)


if __name__=='__main__':unittest.main()
