"""Independent electrical, thermal and traceability checks. Run offline."""
import ast
import json
from itertools import product
from math import isclose
import unittest

import numpy as np

import decay
import record as r
import resistors as ohm


class Tail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((r.D/'results.json').read_bytes())
        cls.opts=cls.data['design']['options']

    def test_records(self):
        self.assertEqual(self.data,json.loads(json.dumps(r.derive(),allow_nan=False)))
        self.assertFalse(any(self.data[k]for k in
                ('release','hardware_verified','service_wait','operation_authorized','native_edits')))
        self.assertEqual(self.data['replay']['unbounded'],32)
        self.assertEqual(self.data['replay']['replayed'],96)
        self.assertEqual(self.data['warm']['bias_rows'],41)

    def test_tags_and_land(self):
        rows=self.data['tails']['links']
        names=[tag for row in rows.values() for tag in row['tags']]
        self.assertEqual(len(names),46)
        self.assertEqual(len(names),len(set(names)))
        self.assertIn('standard',rows['10000.0000000']['tags'])
        self.assertTrue(all(k+'_intact' in rows['10000.0000000']['tags']for k in self.opts))
        # Inspect literal trial dimensions. Do not execute the board factory.
        source=(r.src.L/'early-feed/branch.py').read_text()
        selected={'NAME','PART','REFS','LOCALS','RAD','PADS'}
        fields={n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(source).body
                if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name)
                and n.targets[0].id in selected}
        self.assertEqual(fields['NAME'],'MFR1WS_P15_24')
        self.assertEqual(fields['PART'],'MFR1WSFTE52-1M')
        self.assertEqual(fields['REFS'],('R550','R551','R552'))
        self.assertEqual(fields['LOCALS'],('EARLY_A','EARLY_B'))
        self.assertIn('(drill 1)',source)
        self.assertEqual(2*fields['RAD'],1.90)
        self.assertEqual(len(fields['PADS']),3)
        for a,b in fields['PADS']:
            self.assertAlmostEqual(abs(a-b),15.24)
            self.assertAlmostEqual(abs(a-b)-2*fields['RAD'],13.34)
        self.assertAlmostEqual((15.24-9.5)/2,2.87)

    def test_full_pickup_corner_current(self):
        # Treat a low-side leakage flowing into the tap as the most positive source.
        for high,low,gain,ref,offset,leak in r.OLD.corners():
            for v in (0.,.59069,r.FLOOR,r.B,300.,550.):
                source=(ref-low*leak-v)/(high+low)
                self.assertLessEqual(2*max(0,source),r.S*max(0,r.B-v)+1e-18)

    def test_time_varying_pickups(self):
        # Evolve independently using a symmetric eigenproblem. Alternate live and missing pickups.
        # The positive envelope must dominate even when the active set changes without notice.
        for c1,c2,initial,link in product((40.,120.),(40.,60.),r.STARTS,(2.85e6,3.15e6)):
            cap=np.array([c1,c2])*1e-6
            root=np.sqrt(cap)
            k=1/link
            g=r.load(0,0,1.05)
            G=np.array([[g+k,-k],[-k,k]])
            u=np.linalg.solve(G+np.eye(2)*r.S,np.full(2,r.S*r.B))
            v=np.asarray(initial)
            w=u+300.
            for i,(p,q)in enumerate(product((0,1,2),(2,1,0))):
                dt=(.3,5.,140.)[i%3]
                active=r.S*np.array([p,q])/2
                a=G+np.diag(active)
                steady=np.linalg.solve(a,r.B*active)
                def step(gg,d):
                    b,z=np.linalg.eigh(gg/root[:,None]/root[None,:])
                    return z@(np.exp(-dt*b)*(z.T@(d*root)))/root
                v=steady+step(a,v-steady)
                w=u+step(G,w-u)
                self.assertTrue(np.all(w>=u-1e-11) and np.all(v<=w+1e-11))
                self.assertTrue(np.all(G@u+1e-16>=r.S*np.maximum(0.,r.B-w)))

    def test_worst_positive_injection(self):
        g=r.load(0,0,1.05)
        limits=self.data['limits']
        def last(link,s,j):
            return decay.final(g+s,s,1/link,(j,j))[1]
        for key,s in [('source',r.S),('constant',0)]:
            self.assertAlmostEqual(last(limits[key+'_max_link_ohm'],s,r.S*r.B),r.FLOOR)
        self.assertAlmostEqual(last(3.15e6,r.S,r.S*r.B+limits['extra_constant_injection_each_A']),r.FLOOR)
        q=limits['arms']['no_preload']
        self.assertLess(q['constant']['margin_V'],0)
        self.assertGreater(q['positive_only']['margin_V'],.23)
        self.assertFalse(limits['arms']['ground_path_lost']['connected'])
        self.assertFalse(limits['common_link_loss']['connected'])
        self.assertLess(limits['arms']['only_one_reference']['positive_only']['margin_V'],0)
        # A disconnected pickup cannot release an isolated capacitor.
        self.assertGreater(limits['isolated_zero_pickups_V'],r.FLOOR)
        for path,table in self.data['tails']['high_charge'].items():
            for fault,rows in table.items():
                self.assertIsNone(rows['stranded']['envelope_s'],(path,fault))
                self.assertGreater(rows['equal1M']['at_4s_V'][1],290.)
                self.assertLess(rows['equal680']['envelope_s'],rows['equal1M']['envelope_s'])

    def test_static_limits(self):
        for name,parts in ohm.OPTIONS.items():
            q=self.opts[name]
            self.assertAlmostEqual(ohm.par(q['backup_open_ohm'],q['backup_ohm']),1e4)
            for tag,fault in q['faults'].items():
                survivors=[p for i,p in enumerate(parts)if tag!='short_'+str(i+1)]
                for step in (300,550):
                    check=fault['at'+str(step)]
                    for t in product((.95,.975,1.,1.025,1.05),repeat=len(survivors)):
                        values=[s*z[0]for s,z in zip(t,survivors,strict=True)]
                        i=step/sum(values)
                        self.assertLessEqual(i*max(values),check['max_V']+1e-11)
                        self.assertLessEqual(i*i*max(values),check['max_W']+1e-11)
                    if name=='two' and tag!='intact' and step==550:
                        self.assertLess(check['min_margin_V'],0)
                    else:
                        self.assertGreater(check['min_margin_V'],0)
                    self.assertGreater(check['min_at_100C_W'],0)

    def test_service(self):
        a=self.opts['equal1M']
        self.assertLess(a['worst_low_ohm'],9900)
        self.assertGreater(a['cold_ohm']['60']['window_including_one_backup_fault_ohm'],0)
        self.assertLess(a['cold_ohm']['75']['window_including_one_backup_fault_ohm'],0)
        measured=self.data['design']['service'][-1]
        self.assertGreaterEqual(measured['one_short_low_ohm'],10000)
        self.assertLessEqual(measured['one_open_high_ohm'],10100)
        self.assertLess(measured['change_intact_uA'],0)
        for row in a['scenarios']:
            self.assertAlmostEqual(row['at300_total_W']-row['at300_R17_W'],.03)

    def test_power_and_charge(self):
        for row in self.data['design']['impulse']:
            self.assertAlmostEqual(row['main_J']+row['backup_J'],row['total_J'])
            self.assertAlmostEqual(row['initial_total_W']*row['tau_s']/2,row['total_J'])
        for q in self.data['design']['quartet'].values():
            i=q['initial_mA_at300']/1e3
            p=sum(n*w for n,w in zip(([1,2]if i>.04 else [2]*len(q['per_body_W_at300'])),
                                      q['per_body_W_at300'],strict=True))
            self.assertTrue(isclose(p,i*300))
        for row in self.data['passive']['short']:
            self.assertIsNone(row['peak_A'])
        for label in ('main','R17_open'):
            rows=self.data['passive'][label]
            self.assertGreater(rows[2]['signed_drop_peak_V'],0)
            self.assertLess(rows[3]['signed_drop_peak_V'],0)
            self.assertGreater(rows[3]['link_J'],rows[2]['link_J'])
        self.assertEqual(self.data['design']['R17_open'][2]['survivors'],2)
        self.assertAlmostEqual(self.data['design']['R17_open'][2]['per_part_J'],4.5375)


if __name__=='__main__':
    unittest.main()
