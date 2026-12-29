"""Direct KCL, independent failure points, interval checks and evidence identity."""
import json
import unittest
from pathlib import Path
from itertools import product
import limits as e
import stage
import receipt

D=Path(__file__).resolve().parent


def solve(name,a,b,p,rail,sw,gauge,pin):
    y,z=1/b,1/p+1/gauge
    if not a:return (y*rail+pin)/(y+z)
    x,w=1/a,1/sw
    upper=x if name=='mute'else w
    return ((x+y+w)*pin+upper*y*rail)/((x+y+w)*(y+z)-y*y)


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref=json.loads((D/'results.json').read_bytes())

    def test_inputs(self):
        self.assertEqual(self.ref,json.loads(json.dumps(receipt.build())))
        self.assertEqual(self.ref['board']['board_files'],14)
        self.assertFalse(any(self.ref[k]for k in ('release','hardware_verified','operation_authorized','order')))

    def test_dc(self):
        for name in e.VALUES:
            q=e.static(name)
            h=min(solve(name,*r,14.25,33. if name=='sdz'else 1e6,10e6,-50e-6)
                  for r in e.corners(name))
            self.assertAlmostEqual(q['min_high_V'],h)
            self.assertGreater(h,2.)
            if name!='mode':
                l=max(solve(name,*r,15.75,1e6 if name=='sdz'else 33.,float('inf'),50e-6)
                      for r in e.corners(name))
                self.assertAlmostEqual(q['low_V'],l)
                self.assertLess(l,.8)

    def test_affine(self):
        for name in e.VALUES:
            r=e.faces(name)
            for a,b,p in e.corners(name):
                z=(a+b)*p/(a+b+p)
                x=a*p/(a+b+p)
                alpha=p/(b+p+(a if name=='mute'else 0.))
                gamma=(b+p)/(a+b+p) if name=='mute'else 1.
                for slew,cp,cx,cc in product((-700.,315000.),(145e-9,300e-9),(0.,5e-12),(0.,150e-12)):
                    top=x*(cc-gamma*150e-12)*slew+z*(50e-6+(cx-alpha*cp)*slew)
                    bottom=x*cc*slew+z*(-50e-6+cx*slew)
                    self.assertLessEqual(top,r['upper_V']+1e-12)
                    self.assertGreaterEqual(bottom,r['lower_V']-1e-12)
            self.assertLess(max(r['upper_V'],-r['lower_V']),.3)
            self.assertLess(max(r['rise_V_ms'],r['fall_V_ms']),10.)
        self.assertLess(e.faces('sdz')['start_open_V'],.8)
        self.assertGreater(e.closed_start()['pin_inward_uA'],0.)

    def test_falsify(self):
        q=self.ref
        self.assertGreater(q['necessary']['min_slew_50us_V_ms'],10.)
        self.assertGreater(q['undersized_cap']['drop_V_ms'],10.)
        for name in e.VALUES:
            # Even a 145 nF pin initially at 2 V has too much charge for this collapse.
            self.assertGreater(e.hard_loss(name,145e-9)['min_end_sink_V'],.30)
        self.assertGreater(q['earlier_clamp']['illustrative_knee_V'],.3)
        self.assertLess(q['prior']['controls']['sdz']['source_uA'],50.)

    def test_preclear(self):
        r=stage.stage()
        b=r['bound']
        self.assertAlmostEqual(b['charge_nC'],2.44125)
        self.assertLess(b['final_V'],.217)
        self.assertGreater(b['shunt_inward_uA'],0.)
        self.assertTrue(all(x>0 for x in r['sdz_hold'].values()))
        for k,y in r['slew'].items():
            self.assertLess(max(y['pre_rise_V_ms'],y['pre_fall_V_ms'],y['collapse_V_ms']),10.)
            if k!='mode':self.assertGreater(y['wire_net_uA'],0.)
        self.assertGreater(b['ideal_160uF_loss_at_100mA_V'],3.8)

    def test_histories(self):
        q=self.ref
        for n in ('512','1024'):
            normal=q['checks'][n]['normal']
            self.assertEqual(sum(d['histories']for d in normal.values()),136)
            for k,r in normal.items():
                b=e.faces(k)
                self.assertLess(r['upper_V'],b['upper_V'])
                self.assertGreater(r['lower_V'],b['lower_V'])
                self.assertLess(r['slew_V_ms'],max(b['rise_V_ms'],b['fall_V_ms']))
            special=q['checks'][n]['supervised']
            self.assertEqual(special['count'],80)
            self.assertLess(special['before_V_ms'],10.)
            self.assertLess(special['held_V'],.20)
            self.assertLess(special['collapse_V'],stage.qualify()['final_V'])

    def test_power(self):
        for d in (e.power(),e.power(15.,1.,0.)):
            self.assertAlmostEqual(d['rail_mW'],sum(d['resistors_mW'].values())+d['pins_mW'])
        self.assertAlmostEqual(e.power()['rail_mW'],59.02861632)

    def test_links(self):
        doc=(D/'index.html').read_text()
        for tag,row in self.ref['exact_sources'].items():
            for token in (tag,row['model'],row['seller'],str(row['displayed_CNY'])):
                self.assertIn(token,doc)
        for item in ('2.71610','2.19936','0.21684','9.894','0.20499','59.029','0.33594'):
            self.assertIn(item,doc)


if __name__=='__main__':unittest.main()
