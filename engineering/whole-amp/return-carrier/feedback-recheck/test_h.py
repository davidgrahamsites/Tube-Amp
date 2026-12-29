"""Offline identity, topology, arithmetic and completeness checks for H."""
import itertools
import unittest
import layout as h

T=h.read(h.HERE/'evidence/noise.json')
N=h.read(h.HERE/'evidence/nominal.json')
C=h.read(h.HERE/'evidence/corners.json')
M=h.read(h.HERE/'evidence/matched.json')
STATES=set((va,vp,load,src) for (va,vp),load,src in itertools.product(
    [(11.451,14.25),(15.75,15.72)],(False,True),(100,1000000)))


def state(r):
    return tuple(r[k] for k in ('VA_V','VP_V','heavy','source_ohm'))


class Recheck(unittest.TestCase):
    def test_inputs(self):
        parts,area,old=h.evidence()
        for result in (N,C,M,T):
            self.assertTrue(result['hold'] and not result['release'] and not result['hardware_verified'])
            self.assertEqual(result['TI'],old['TI'])
            for f,digest in result['files'].items():
                self.assertEqual(h.digest(h.g.WHOLE/f),digest,f)
        self.assertEqual(len(area),16)
        for net in ('FB','COMP','EQMID'):
            a=area[net]
            estimate=(a['pad_mm2']+a['trace_mm2'])*.0088541878128*4.2/.12
            self.assertAlmostEqual(estimate,N['area'][net]['area_pF'],places=7)
        self.assertEqual(area['FB']['vias'],1)

    def test_wiring(self):
        parts,area,_=h.evidence()
        d=h.fixture(parts,area,(11.451,14.25,True,100))
        for line in ['R219 EQMID FB 499','R220 FB COMP 499','C148 COMP 0 2.2n',
                     'C6 SUM_LP EQ_OUT 18p','C9 LP_IN EQMID 47p','R17 MID_RAW BIAS5 10000']:
            self.assertEqual(d.count(line),1)
        for row in C['rows']:
            deck=h.fixture(parts,area,state(row),factors=row['scales'])
            raw={s[0]:s[3] for s in (line.split() for line in deck) if s[0] in h.NEW}
            for key,v,scale in zip(C['order'],(499,499,2.2),row['scales']):
                self.assertAlmostEqual(float(raw[key].rstrip('n')),v*scale,places=7)

    def test_main(self):
        self.assertEqual(len(N['rows']),16)
        self.assertEqual({(state(r),r['unit']) for r in N['rows']},set(itertools.product(STATES,'AB')))
        for r in N['rows']:
            m=r['loop']
            self.assertTrue(m['passed'] and r['step']['passed'])
            self.assertLess(r['step']['settle_us'],50)
            self.assertLess(r['step']['tail_mV'],.1)
            self.assertEqual(len(m['unity_Hz_PM_deg']),1)
            self.assertEqual(len(m['negative_real_Hz_GM_dB']),1)
            if r['unit']=='B':
                self.assertGreater(r['change']['G']['step_mV'],5)
                self.assertGreater(r['change']['G']['PM_deg'],30)
        for record in N['audio']:
            bias=record['bias']
            self.assertLess(abs(bias['eqmid']-bias['vp']/2),.001)
            self.assertLess(abs(bias['fb']-bias['comp']),1e-6)

    def test_tolerances(self):
        actual={(state(r),r['unit'],tuple(r['scales'])) for r in C['rows']}
        extremes=itertools.product((.999,1.001),(.999,1.001),(.95,1.05))
        self.assertEqual(actual,set(itertools.product(STATES,'AB',extremes)))
        self.assertEqual(len(C['rows']),128)
        self.assertTrue(all(r['loop']['passed'] for r in C['rows']))
        for r in C['checks']:
            row=C['rows'][r['row']]
            self.assertEqual(row['loop']['minimum_phase_deg'],
                min(x['loop']['minimum_phase_deg'] for x in C['rows'] if x['unit']==row['unit']))
            self.assertLess(r['independent']['max_fraction'],1e-7)
            for k in ('minimum_phase_deg','minimum_gain_dB'):
                self.assertAlmostEqual(r['fine'][k],row['loop'][k],delta=.006)
            for k,tol in [('peak_mV',.001),('settle_us',.03)]:
                self.assertAlmostEqual(r['step_40ns'][k],r['step_10ns'][k],delta=tol)

    def test_controls(self):
        self.assertEqual([r['R17_ohm'] for r in C['R17_control']],[10000,1000,100])
        ref=C['R17_control'][0]
        base=next(r for r in N['rows'] if r['unit']=='B' and state(r)==state(ref))
        self.assertEqual(ref['loop'],base['loop'])
        self.assertEqual(ref['step'],base['step'])
        self.assertEqual(len(C['FB_sensitivity']),12)
        self.assertEqual({r['FB_pF'] for r in C['FB_sensitivity']},{3,6,15})
        self.assertTrue(all(r['loop']['passed'] for r in C['FB_sensitivity']))

    def test_resistor_noise(self):
        self.assertEqual({state(x) for x in T['rows']},STATES)
        self.assertEqual(len(T['rows']),8)
        self.assertEqual(T['points'],1201)
        for row in T['rows']:
            for ref in ['R219','R220']:
                tr=row['transfers'][ref]
                self.assertLess(tr['max_Norton_fraction'],1e-7)
                self.assertLess(tr['max_grid_fraction'],1e-5)
            for case in row['results']:
                density=4*1.380649e-23*(case['resistor_C']+273.15)*499
                for key in ('EQMID','EQ_OUT','LINP_minus_LINN'):
                    var=sum(row['transfers'][ref]['equivalent_band_Hz'][key] for ref in ['R219','R220'])
                    self.assertAlmostEqual((density*var)**.5*1e9,case['total_nVrms'][key],delta=.00001)
                    self.assertGreater(case['R219_nVrms'][key],case['R220_nVrms'][key])
                self.assertLess(case['total_nVrms']['LINP_minus_LINN'],449)

    def test_audio(self):
        self.assertEqual({state(x) for x in M['rows']},STATES)
        for r in M['rows']:
            self.assertTrue(r['G']['A']['passed'] and not r['G']['B']['passed'])
            self.assertEqual(r['H_vs_G']['points'],301)
            self.assertLess(r['H_vs_G']['peak_abs_dB'],.00046)
            self.assertLess(r['H_vs_G']['peak_abs_deg'],.012)
            self.assertLess(r['H_vs_trial']['peak_abs_dB'],.000001)


if __name__=='__main__':
    unittest.main()

