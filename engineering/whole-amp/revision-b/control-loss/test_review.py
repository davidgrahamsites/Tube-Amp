"""Compare the closed forms with a two-node, implicit trapezoid integration."""
from itertools import product
from pathlib import Path
import unittest

import rail
import review


def rc(q,kind,cap=1e-10,n=8192):
    # The second 100 pF capacitor sits at the chip. Vary cable capacitance separately.
    # For SDZ the open cable is referenced to BENCH_15V in the negative excursion test.
    a,b,p=q
    dt=1e-4/n
    step=15.75/n
    line=1./b
    g=1./a+line
    j=1./p+line
    h=2*cap/dt
    hp=2e-10/dt
    det=(g+h)*(j+hp)-line*line
    if kind=='mute':
        x,y=(15.75*(p+b)/(a+b+p),15.75*p/(a+b+p))
    elif kind=='enable':
        x,y=15.75,15.75*p/(p+b)
    else:
        assert kind=='coupled'
        x,y=0.,0.
    highest=-100.
    for k in range(n):
        v=15.75-(k+1)*step
        inj=(2*v+step)/a if kind=='mute' else -h*step if kind=='coupled' else 0.
        c=(h-g)*x+line*y+inj
        d=line*x+(hp-j)*y
        x=(c*(hp+j)+line*d)/det
        y=(d*(h+g)+line*c)/det
        # Apply ideal forward-only contact by checking whether x would cross below V.
        # This does not use the release instant or eigenvalues from rail.py.
        if kind=='enable' and x<v:
            x=v
            y=(d+line*x)/(hp+j)
        highest=max(highest,y-v)
    return y,highest


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=review.build()

    def test_screen(self):
        self.assertEqual(self.d,review.read('screen.json'))
        self.assertFalse(self.d['hardware_verified'] or self.d['approved'] or self.d['order'])
        self.assertEqual(self.d['changed']['R15'],['43.2k','MUTE','GND'])
        self.assertEqual(self.d['changed']['R16'],['33k','MODE_BD','GND'])

    def test_reference(self):
        old=review.read('../bridge-support/screen.json')
        rows=self.d['drop']['samples']
        for u,v in zip(old['drop']['open_mute'],rows,strict=True):
            self.assertEqual((u['pF'],u['fall_ms']),(v['chip_pF'],v['fall_ms']))
            self.assertAlmostEqual(u['end_V'],v['old_mute_V'])
        counts=self.d['drop']['failures']
        self.assertEqual((len(rows),counts['old_mute_V'],counts['old_mode_V']),(9,4,2))
        self.assertEqual(sum(counts.values()),6)
        self.assertGreater(self.d['cable']['old_pull_shunt_V'],.3)

    def test_dc(self):
        d=self.d['logic']
        old=self.d['original']['extremes']
        self.assertAlmostEqual(d['sdz_low']['min_source_limit_uA'],old['sdz_max_source_uA'])
        self.assertAlmostEqual(d['sdz_high']['loaded_min_V'],old['sdz_closed_V'])
        for pin in ('mute_high','mode_high','sdz_high'):
            self.assertGreater(d[pin]['loaded_min_V'],2)
            self.assertLess(d[pin]['required_rail_V'],14.25)
        self.assertAlmostEqual(d['mode_high']['min_sink_limit_uA'],60.06888568)
        self.assertAlmostEqual(d['mute_high']['loaded_min_V'],2.08418893)
        for pin in ('mute_low','sdz_low'):
            self.assertGreater(d[pin]['source_50uA_max_V'],.8)
            self.assertLess(d[pin]['no_bias_max_V'],.8)

    def test_waveforms(self):
        # Test all eight resistance endpoints for each two-capacitor branch.
        # 0.1 ms, 100 pF at each node. Grounded cable unless explicitly coupled.
        for q in product(rail.pair(22000.),rail.PIN,rail.pair(43200.)):
            analytic=rail.falling(*q,1e-10,1e-10,1e-4)[0]
            value,peak=rc(q,'mute')
            self.assertAlmostEqual(value,analytic,delta=1e-6)
            self.assertAlmostEqual(peak,value)
        for q in product(rail.PIN,rail.PIN,rail.SHUNT):
            analytic=rail.release(*q,1e-10,1e-10,1e-4)[0]
            value,peak=rc(q,'enable')
            self.assertAlmostEqual(value,analytic,delta=1e-6)
            self.assertAlmostEqual(peak,value)
        y=rc((101000.,99000.,33330.),'coupled')[0]
        self.assertTrue(-.22724<y<-.22722)
        self.assertLess(rc((101000.,99000.,33330.),'coupled',150e-12)[0],-.3)

    def test_failure_edges(self):
        cable=self.d['cable']
        a,b,c,d,e,f=cable['scan']
        self.assertLess(c['mute_V'],.3)
        self.assertGreater(min(d['mute_V'],e['sdz_V'],f['mute_V']),.3)
        self.assertTrue(207<cable['mute_ground_max_pF']<208)
        self.assertTrue(132<cable['sdz_to_rail']['max_cross_pF']<133)
        self.assertTrue(16.1<cable['leakage']['sdz']['direct_rail_budget_pF']<16.2)
        for pin,q in cable['leakage'].items():
            self.assertGreater(min(q['pin_source_limit_uA'],q['pin_sink_limit_uA']),2.54,pin)

    def test_heat(self):
        p=self.d['power']
        q=p['closed_hot_50uA']
        self.assertLess(max(p['full_drop_mW'].values()),11.4)
        self.assertLess(q['plus_fault_mW'],p['pin_in_rails_limit_mW'])
        self.assertAlmostEqual(q['rail_mW'],sum(q['resistor_mW'].values())+q['pin_mW'])
        self.assertAlmostEqual(p['added_closed_bound_mW'],10.81736975)

    def test_page(self):
        html=(Path(__file__).parent/'index.html').read_text()
        for code,r in self.d['china'].items():
            for text in [code,r['part'],r['link'],format(r['stock'],','),str(r['page_CNY'])]:
                self.assertIn(text,html)
        for section in ['pins','bias','drop','wire','heat','parts','key']:
            self.assertIn('id="'+section+'"',html)


if __name__=='__main__':
    unittest.main()
