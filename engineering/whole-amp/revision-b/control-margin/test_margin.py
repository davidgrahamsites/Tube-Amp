"""Independent two-node integration, fixed-bias checks, and deliberate failure cases."""
from itertools import product
import json
import unittest
import bias
import dynamic
import record


def ramp(kind,parts,us,cp,cc,cross=0.,bias_A=0.,n=2048):
    # Fixed open contacts. The open J4 carries capacitance to the falling rail.
    # Constant slope and trapezoidal integration. Both capacitor currents are explicit.
    a,b,p=parts
    v=15.75
    dt=us*1e-6/n
    step=v/n
    x=1/a
    y=1/b
    z=1/p
    r=2*cc/dt
    h=2*cp/dt
    aa=x+y+r
    dd=y+z+h
    det=aa*dd-y*y
    def solve(f,g):return (dd*f+y*g)/det,(aa*g+y*f)/det
    railed=kind=='mute'
    initial=15.75*x if railed else 0.
    dc=(x+y)*(y+z)-y*y
    u=(initial*(y+z)+bias_A*y)/dc
    pin=(initial*y+bias_A*(x+y))/dc
    for i in range(n):
        drive=(2*v-step)*x if railed else 0.
        u,pin=solve((r-x-y)*u+y*pin+drive-2*cross*step/dt,
                    (h-y-z)*pin+y*u+2*bias_A)
        v-=step
    return pin


def moving(kind,parts,cap_pF,leak,rail_cable,rail_pin,change):
    # Backward Euler stays dissipative even at a hard contact closure.
    a,b,p=parts
    n=1800
    dt=50e-6/n
    cc=150e-12/dt
    cp=cap_pF*1e-12/dt
    cross_c=rail_cable*1e-12/dt
    cross_p=rail_pin*1e-12/dt
    x,y,z=1/a,1/b,1/p
    gnd=kind=='mute'
    v=u=r=0.
    high=low=highest_pin=0.
    for k in range(4*n):
        # Ramp, partial fall, rebound and full loss. All ramps <=315 V/ms.
        m=k//n
        w=15.75*((k%n+1)/n)
        now=(w,15.75-.75*w,3.9375+.75*w,15.75-w)[m]
        conductance=1/33. if change and (k//127)%2 else 0.
        ic=conductance if not gnd else x
        f=cc*u+cross_c*(now-v)+ic*now
        g=cp*r+cross_p*(now-v)+leak*1e-6
        aa=x+y+conductance+cc
        dd=y+z+cp
        det=aa*dd-y*y
        u,r=(dd*f+y*g)/det,(aa*g+y*f)/det
        v=now
        high=max(high,r-v)
        low=min(low,r)
        highest_pin=max(highest_pin,r)
    return high,low,highest_pin


class Trial(unittest.TestCase):
    def test_reference_failures(self):
        self.assertGreater(ramp('mute',(22220.,99000.,43632.),50,1e-10,1e-10),.42)
        self.assertAlmostEqual(ramp('sdz',(101000.,99000.,33330.),100,1e-10,150e-12,150e-12),
                               -.34083808,delta=1e-7)
        self.assertLess(ramp('sdz',(101000.,99000.,33330.),50,1e-10,150e-12,150e-12),-.65)

    def test_nominal_and_counterexample(self):
        parts=(5151.,99000.,33330.)
        self.assertAlmostEqual(ramp('mute',parts,50,100e-12,150e-12),.249617079,delta=1e-6)
        self.assertAlmostEqual(ramp('sdz',parts,50,100e-12,150e-12,150e-12),-.059004617,delta=1e-6)
        failed=ramp('mute',parts,50,100e-12,150e-12,bias_A=5e-6)
        print('100 pF +5 uA open MUTE counterexample',failed,'V')
        self.assertGreater(failed,.37)
        self.assertLess(ramp('mute',parts,50,50e-12,150e-12,bias_A=5e-6),.3)

    def test_signs_and_contacts(self):
        count=0
        for cap,leak in [(100,1),(50,5)]:
            bounds=dynamic.stress(bias.OPTIONS['equal'],cap,leak)
            for name in ('mute','sdz'):
                limits=bounds['controls'][name]
                for side,cc,cp,closed in product((-1,1),(0.,150.),(0.,5.),(False,True)):
                    high,low,highest_pin=moving(name,(5151.,99000.,33330.),cap,leak*side,cc,cp,closed)
                    self.assertLessEqual(high,limits['max_above_V'])
                    self.assertGreaterEqual(low,limits['min_to_ground_V'])
                    if name=='sdz' and not closed:self.assertLessEqual(highest_pin,limits['disabled_start_V'])
                    count+=1
        self.assertEqual(count,64)

    def test_all_corners(self):
        for state in dynamic.run(bias.OPTIONS['equal'])['slew']:
            self.assertEqual(state['reserve_V']>0,(state['pin_pF'],state['leakage_uA'],state['rate_V_ms'])!=(100,5,315.))
            for name in ('sdz','mute'):
                ref=state['controls'][name]
                for a,b,p in product(bias.pair(5100.),bias.pair(1e5),bias.pair(33e3)):
                    self.assertLessEqual((a+b)*p/(a+b+p),ref['path_ohm']+1e-10)
                    self.assertLessEqual(a*p/(a+b+p),ref['cross_ohm']+1e-10)
                    self.assertLessEqual(p/((a if name=='mute' else 0.)+b+p),ref['ratio']+1e-12)

    def test_dc(self):
        values=bias.screen(bias.OPTIONS['equal'])
        for k in ('sdz','mute','mode'):
            d=values[k]
            self.assertGreater(d['high_V'],2.)
            self.assertGreater(d['sink_uA'],50.)
            self.assertLess(d['require_V'],14.25)
            if k!='mode':
                self.assertGreater(d['low_forced_V'],.8)
                self.assertLess(d['low_zero_V'],.8)
                self.assertGreater(d['source_uA'],30.)
                self.assertLess(d['open_ohm'],bias.OPEN)

    def test_offers(self):
        html=(record.HERE/'index.html').read_text()
        parts=record.read(record.HERE/'results.json')['parts']
        for key,r in parts.items():
            for token in [key,r['model'],r['seller'],format(r['stock'],','),str(r['shown_CNY'])]:
                self.assertIn(token,html)

    def test_receipt(self):
        d=record.build()
        self.assertEqual(json.loads(json.dumps(d)),record.read(record.HERE/'results.json'))
        self.assertFalse(any(d[t]for t in ('release','hardware_verified','operation_authorized')))
        q=d['cases']['equal']['dc']['high']
        self.assertAlmostEqual(sum(q['R_mW'].values())+q['input_pins_mW'],q['total_mW'])
        self.assertAlmostEqual(q['total_mW'],102.420764143)


if __name__=='__main__':unittest.main()
