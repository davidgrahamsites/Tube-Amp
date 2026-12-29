"""Independent balances, raw-discharge trajectories, held-source power and switch checks."""
from itertools import product
from math import inf
import csv
import unittest
import numpy as np
import logic
import loss_logic
import series
import feed
from records import D,E,W,read,digest

DOC=read(D/'evidence/logic.json')


def static_pair(name,a,b,p,v,s,probe,sink):
    g=1/a if name=='mute'else 1/s
    h=1/s if name=='mute'else 1/a
    mat=np.array([[g+h+1/b,-1/b],[-1/b,1/b+1/p+1/probe]])
    return np.linalg.solve(mat,[g*v,-sink])


def rk_step(x,dt,t,f):
    a=f(t,x)
    b=f(t+dt/2,x+dt*a/2)
    c=f(t+dt/2,x+dt*b/2)
    d=f(t+dt,x+dt*c)
    return x+dt*(a+2*b+2*c+d)/6


class LogicTests(unittest.TestCase):
    def test_inputs_and_holds(self):
        for key in ('release','operation_authorized','order','hardware_verified'):
            self.assertFalse(DOC[key])
        for file,sha in DOC['basis'].items():
            self.assertEqual(digest(W/file),sha)

    def test_static_inputs(self):
        for values in (logic.F,logic.RECOVERY,logic.TRIAL,series.SHORT,series.TIGHT):
            for pin in ('sdz','mute'):
                for (a,b,p),v,s,load,i in product(logic.corners(pin,values),(13.1,15.75),
                        (33.,1e6),(10e6,inf),(58e-6,-13e-6)):
                    q=logic.point(pin,a,b,p,v,s,load,i)
                    u,x=static_pair(pin,a,b,p,v,s,load,i)
                    self.assertAlmostEqual(q['command'],u,places=10)
                    self.assertAlmostEqual(q['pin'],x,places=10)
        q=DOC['logic']['static']
        for key in logic.TAG:
            self.assertLess(q['F']['13.1'][key]['min_high_V'],2.)
            self.assertGreater(q['clamped']['13.1'][key]['min_high_V'],2.)
            self.assertLess(q['leaky']['13.1'][key]['min_high_V'],2.)

    def test_wire_release(self):
        for name in ('sdz','mute'):
            r=DOC['logic']['release'][name]['150']
            a,b,p,cp,probe,current=r['terms']
            g=1/a if name=='mute'else 1/1e6
            h=1/1e6 if name=='mute'else 1/a
            rail=13.1 if name=='mute'else 15.75
            def f(t,state):
                u,v=state
                return np.array([(g*(rail-u)-h*u+(v-u)/b)/150e-12,
                    ((u-v)/b-v/p-v/(probe or inf)-current)/cp])
            dt=r['time_us']*1e-6/500
            y=np.array([r['contact_u0'],r['pin_v0']])
            for n in range(500):y=rk_step(y,dt,n*dt,f)
            self.assertTrue(y[1]>=2-1e-9 if name=='mute' else y[1]<=.8+1e-9)

    def test_unclamped_ramp(self):
        # All eight corners at 150 pF. Compare an independent trapezoidal recurrence.
        for values in (logic.TRIAL,logic.LIGHT,logic.F):
            worst=-1
            for a,b,p in logic.corners('mute',values):
                y=static_pair('mute',a,b,p,15.75,inf,inf,-5e-6)
                g=np.array([[1/a+1/b,-1/b],[-1/b,1/p+1/b]])
                k=2*150e-12*np.eye(2)/(50e-6/512)
                m=np.linalg.inv(k+g)
                for n in range(512):
                    u=15.75*(512-n-.5)/512
                    y=m@((k-g)@y+[2*u/a,1e-5])
                worst=max(worst,y[1])
            self.assertAlmostEqual(worst,loss_logic.raw_end(values,150.),places=6)
            self.assertGreater(worst,.3)

    def test_all_control_cases(self):
        a=DOC['logic']
        for k in ('sdz','mute'):
            row=a['low_faces'][k]
            self.assertGreater(row['base']['pin_uA'],0)
            self.assertLess(row['more_cap']['pin_uA'],0)
            self.assertLess(row['more_leak']['pin_uA'],0)
            self.assertGreater(a['static']['clamped']['13.1'][k]['forced_low_V'],.8)
        power=DOC['power']['controls']['clamped']
        self.assertEqual(len(power['states']),32)
        self.assertLess(power['high']['demand_mW'],power['full_rail_mW'])
        self.assertLess(max(power['parts_with_0V70_mW'].values()),power['derated_at_90C_mW'])
        t=DOC['loss']['timing']
        self.assertLess(t['after_overdrive_step_V'],t['needed_V'])
        case=next(r for r in t['cases']if r['load_A']==1. and r['cap_uF']==120.)
        self.assertLess(case['from_trip_us'],t['fixed_supply_settle_us'])
        self.assertGreater(case['after_300us_V'],10.)

    def test_feed_rows(self):
        archive=read(E/'board-loads.json')['results']
        with (D/'evidence/feed.csv').open()as fh:rows=list(csv.DictReader(fh))
        with (D/'evidence/feed-series.csv').open()as fh:series_rows=list(csv.DictReader(fh))
        self.assertEqual(len(rows),576)
        self.assertEqual([r['key']for r in rows],list(archive))
        for old,new in zip(rows,series_rows,strict=True):
            x=archive[old['key']]
            self.assertEqual(old['key'],new['key'])
            subtotal=sum(float(old[k]) for k in ('u1_15_A','logic_15_A','divider_15_A','bulk_A','analog_A'))
            self.assertAlmostEqual(.019+subtotal+float(old['field_W'])/15,x['active_15V_A'],places=10)
            for v,d in product(feed.RAILS,feed.DROPS):
                off=feed.label(v,d,False)
                on=feed.label(v,d,True)
                delta=10+5*(v-d-12)/6
                self.assertAlmostEqual(float(old[on])-float(old[off]),delta,places=9)
                for name in series.STOCK:
                    self.assertAlmostEqual(float(new[name+'_'+on])-float(new[name+'_'+off]),delta,places=9)
                self.assertAlmostEqual(float(old[off])-float(new['reference_'+off]),
                    1000*(v/(2*494.01)-series.current(v)['combined_A']),places=9)

    def test_thermal_identity_only(self):
        for key in ('held_feed_U6','held_feed_U6_series'):
            self.assertEqual(len(DOC[key]),36)
            for row in DOC[key]:
                self.assertEqual(row['count'],464)
                p=row['highest_loss']
                self.assertAlmostEqual(p['input_A']*p['held_upper_V']-14.5*p['out_A'],p['peak_W'])
                self.assertAlmostEqual(p['prior_W']+p['added_vs_step_W'],p['peak_W'])
                self.assertEqual(p['index'],102)

    def test_series_gates(self):
        s=DOC['series']
        self.assertGreater(s['hold']['drain_mA'],5)
        self.assertLess(s['hold']['end_V'],.05)
        self.assertTrue(s['states']['reference']['pin_logic_ok'])
        self.assertTrue(s['states']['reduced']['pin_logic_ok'])
        self.assertLess(s['states']['local']['full_J4_pF']['cmd_uA'],0)
        for row in s['driver']:
            self.assertGreater(row['min_LED_mA'],5)
            self.assertLess(row['max_LED_mA'],30)
            self.assertLess(row['limit_short_mA'],50)
            if row['v']>=14.5:self.assertGreater(row['available_10ohm_V'],5.)
        self.assertLess(s['driver'][2]['available_33ohm_V'],5.)


if __name__=='__main__':unittest.main()
