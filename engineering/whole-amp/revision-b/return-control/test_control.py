"""Independent arithmetic, circuit connectivity and fault cases for this comparison only."""
import csv,json,unittest
from itertools import product
from math import isclose
from collections import Counter
from records import E
from options import inputs
from fault_hold import pins


def read(name):
    return json.loads((E/name).read_bytes())


def csv_rows(name):
    with (E/name).open()as f:return list(csv.DictReader(f))


class Connections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=read('two-timer.json')['components']
        cls.p={k:v['pins']for k,v in cls.data.items()}

    def test_supplier_coverage(self):
        actual=Counter(x['tag']for x in self.data.values()if x['scope']=='Control')
        b=csv_rows('parts-two.csv')
        self.assertEqual(actual,Counter({x['tag']:int(x['count'])for x in b}))
        self.assertEqual(sum(actual.values()),164)
        self.assertTrue(all(int(r['total'])>=int(r['rounding_trial']) for r in b))
        self.assertEqual(len(b),30)

    def test_open_and_power(self):
        seen=Counter(v for row in self.p.values()for v in row.values())
        self.assertEqual({k for k,n in seen.items()if n==1},
            {'NC26','NC3','NC4','NC7','NC15','NC16','NC23','NC12E','NC12X','NC_U2'})
        self.assertNotIn('BENCH_15V',seen)
        self.assertNotIn('R10',self.p)
        self.assertNotIn('R13',self.p)
        for part,pin,net in [('J2','1','RAW'),('J2','2','GND'),('J7','1','VP'),('C3','1','VA'),
               ('U1','8','VA'),('C25','1','VP'),('CX27B','1','VP'),('U12','5','V3'),('U10','TAB','IOUT')]:
            self.assertEqual(self.p[part][pin],net)
        self.assertEqual(self.data['C25']['tag'],'100n')
        self.assertEqual(self.data['CX27B']['tag'],'100u')
        for ref in ('U3','U4','U7'):
            self.assertEqual(self.p[ref]['1'],'RUN')
            self.assertEqual(self.p[ref]['5'],'VA')
        for i in (17,18,19,31,32):self.assertEqual(self.p['U2'][str(i)],'VP')
        self.assertEqual(self.p['U2']['4'],self.p['U2']['5'])
        self.assertEqual(self.p['U2']['4'],'GND')

    def test_analog_and_poles(self):
        self.assertEqual(list(self.p['U11'].values()),
            'MUTE_DRV SD_DRV VP REF SD_S PLAY_S REF REF F_S REF_RUN RUN_S GND GOOD_RUN GOOD_F'.split())
        for ref,nodes in {'Q1':'RUN SINK_D LED_RETURN','Q6':'DRIVE6 GND SINK_D',
               'Q11':'DRIVE11 GND CLAMP_D','Q3':'RUN CLAMP_D SHUNT_GATE',
               'Q2':'SHUNT_GATE GND DISCHARGE','Q4':'G4 LED_RETURN LED3','Q5':'G5 LED_RETURN LED3',
               'Q9':'GATE9 GND FAULT_BAD','Q10':'GATE10 GND RUN_BAD'}.items():
            self.assertEqual(list(self.p[ref].values()),nodes.split())
        for n,gate in ((1,'MODE_BD'),(2,'SDZ'),(12,'MUTE')):
            self.assertEqual(list(self.p['DCL'+str(n)].values()),['GND','VP',gate])
            self.assertEqual(self.p['U2'][str(n)],gate)
        chain=['LED1','LED2','LED3','LED4','LED_RETURN']
        for i in range(1,5):
            k=self.p['K'+str(i)]
            self.assertEqual((k['1'],k['2']),(chain[i-1],chain[i]))
            self.assertEqual([k['1'],k['2']],list(self.p['RK'+str(i)].values()))
        self.assertEqual(self.p['K3']['4'],self.p['U2']['10'])
        self.assertEqual(self.p['K4']['4'],self.p['U2']['11'])

    def test_logic_pin_equivalence(self):
        # Re-evaluate the actual exported gate pins, independently of the netlist factory.
        operators=[]
        for ref in ['U17','U18','U19','U20','U21','U22','U26','U27','U28']:
            w=self.p[ref]
            self.assertEqual((w['7'],w['14']),('GND','V3'))
            if ref in ('U17','U26'):
                for a,y in ((1,2),(3,4),(5,6),(9,8),(11,10),(13,12)):
                    operators.append((w[str(a)],'GND',w[str(y)],'inv'))
            else:
                for a,b,y in ((1,2,3),(4,5,6),(9,10,8),(12,13,11)):
                    operators.append((w[str(a)],w[str(b)],w[str(y)],'or'if ref in ('U18','U27')else'and'))
        self.assertEqual(len(operators),len(set(x[2]for x in operators)))
        count=0
        for sample in product((False,True),repeat=12):
            u,r=sample[:5],sample[5:9]
            e,m,p,run,fault=u
            s,done,enf=sample[9:]
            nets=dict(RUN_BAD=not run,FAULT_BAD=fault,E=e,Mwire=m,Pwire=p,GND=False,
                       EN_F=enf,S=s,DONE=done,**{'R'+str(i):v for i,v in enumerate(r)})
            pending=operators.copy()
            while pending:
                before=len(pending)
                for a,b,y,op in pending.copy():
                    if a not in nets or b not in nets:continue
                    nets[y]=not nets[a]if op=='inv'else (nets[a]or nets[b])if op=='or'else (nets[a]and nets[b])
                    pending.remove((a,b,y,op))
                if len(pending)==before:raise AssertionError(pending)
            expected=pins(u,r,s,done,enf)
            for name in ['MR0','MR1','MR2','MR3','MR_S','MR_T1','SDCMD','SINK','G7','G8','DISCHARGE_RELEASE','PLAY']:
                if nets[name]!=expected[name]:raise AssertionError((name,sample))
            count+=1
        self.assertEqual(count,4096)
        for n,reset,mr in ((13,'R0','MR0'),(14,'R1','MR1'),(15,'R2','MR2'),
                 (16,'R3','MR3'),(23,'S','MR_S'),(24,'T1','MR_T1'),(25,'DONE','T1')):
            w=self.p['U'+str(n)]
            self.assertEqual([w[k]for k in '12356'],[reset,'GND',mr,'V3','V3'])
            self.assertEqual(self.p['RP'+str(n)],{'1':'V3','2':reset})
        for ct in ('CT24','CT25'):self.assertEqual(self.data[ct]['tag'],'1u')


class Limits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w=read('fault.json')
        cls.a=read('results.json')

    def test_LED_extremes(self):
        a=self.a['new']
        lower=(9.78e-6*72100*.995-.00638)/(133.5*1.005)+9.8e-6-20e-6-1.5/99000
        upper=(10.22e-6*72100*1.005+.00638)/(133.5*.995)+10.2e-6
        self.assertAlmostEqual(lower*1000,a['IF_min_mA'])
        self.assertAlmostEqual(upper,a['led_A'])
        self.assertGreater(lower,.00515)
        self.assertLess(self.a['failed']['IF_min_mA'],5.)
        self.assertLess(self.a['losses']['short_mA'],30.)
        self.assertGreater(self.a['losses']['short_plus_one_live_mW'],100.)

    def test_filter_and_capture(self):
        x=self.a['edges']
        self.assertGreater(x['SDZ_MUTE']['high_V'][0],2.)
        self.assertGreater(x['SDZ_MUTE']['low_head_uA'][0],0.)
        self.assertLess(x['slow_clamp_failure']['low_head_uA'][0],0.)
        self.assertLess(x['wire_failure']['limits']['low_margin_V'][0],0.)
        self.assertGreater(x['contacts']['limits']['high_margin_V'][0],0.)
        y=self.a['capture']
        self.assertGreater(y['storage_us'],y['capture_us'])
        self.assertLess(y['low_cap_5nF_us'],y['capture_us'])
        self.assertLess(y['earlier_gate_V'],y['high_V'])
        self.assertGreater(y['gate_V'],y['high_V'])
        self.assertGreater(self.a['VA']['support_ms'],self.a['VA']['C2_clear_ms'])
        self.assertLess(self.a['VA']['loss_180ms_mV'],50.)

    def test_timing(self):
        expected=(1.23-.05)*.6e-6*.60/240e-9
        v=self.w['variants']
        self.assertAlmostEqual(expected,v['one']['window']['lower_s'])
        self.assertLess(v['one']['window']['early_sensitivity_s'],1.405)
        self.assertAlmostEqual(expected+.012,v['two']['window']['one_CT_open_s'])
        self.assertLess(v['three']['window']['one_CT_open_s'],1.405)
        for q in v.values():
            for t in ('powered','cleared_early'):
                self.assertIn('SDCMD',q['scenarios'][t][3]['asserted'])
                self.assertNotIn('SINK',q['scenarios'][t][3]['asserted'])
                self.assertNotIn('SDCMD',q['scenarios'][t][-1]['asserted'])
            self.assertNotIn('SDCMD',q['scenarios']['supply_lost'][2]['asserted'])

    def test_all_rows(self):
        parts,base,prior=inputs()
        count=0
        for name,opt in self.w['variants'].items():
            rows=csv_rows('feed-'+name+'.csv')
            growth=sum(opt['power']['extra_uA'].values())/1000.
            for old,new in zip(base,rows,strict=True):
                self.assertEqual(old['key'],new['key'])
                for k in old:
                    if k=='key':continue
                    self.assertAlmostEqual(float(new[k])-float(old[k]),growth)
                    count+=1
            off=[v for v in opt['power']['cases']if not v['right_on']]
            self.assertLess(max(r['V3_short_add_mA']for r in off),39.)
            self.assertAlmostEqual(max(r['addition_mA']for r in off),34.99172382665541+growth)
        self.assertEqual(count,20736)
        two=self.w['variants']['two']
        self.assertLess(two['steady'][2]['stable_lit_mA'],35)
        self.assertGreater(two['steady'][2]['adverse_50uA_fault_mA'],35)
        self.assertGreater(two['power']['VP_to_3mA_uA'],0)
        self.assertLess(self.w['variants']['three']['power']['VP_to_3mA_uA'],0)
        self.assertAlmostEqual(self.w['board']['reference_mm2'],108*64-8)

if __name__=='__main__':unittest.main()
