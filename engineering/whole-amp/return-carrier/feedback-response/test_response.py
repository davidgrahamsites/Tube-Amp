"""Offline K and H verification. Require complete signed cases and preserve the tradeoffs."""
import itertools
import unittest
import bind
from bind import E,h,p
from matrix import CORNERS
from crosscheck import state_of

get=lambda n:h.read(E/(n+'.json'))
ROWS=get('low')['rows']+get('high')['rows']
NOM=[r for r in ROWS if r['scales']==[1,1,1]]
CHECK=get('crosscheck')


class Response(unittest.TestCase):
    def test_sealed_board(self):
        self.assertEqual(bind.check(),get('binding'))
        self.assertEqual(get('binding')['identical_decks'],72)
        self.assertTrue(get('binding')['board_sha256'].startswith('b943a5289e82'))

    def test_matrix(self):
        expected=set(itertools.product(p.STATES,[(1,1,1)]+CORNERS))
        self.assertEqual(len(ROWS),len(expected))
        self.assertEqual({(state_of(r),tuple(r['scales'])) for r in ROWS},expected)
        for row in ROWS:
            self.assertEqual(row['audio_vs_H']['points'],301)
            self.assertLess(row['audio_vs_H']['peak_abs_dB'],.00044)
            self.assertLess(row['audio_vs_H']['peak_abs_deg'],.012)
            self.assertLess(abs(row['bias']['eqmid']-row['VP_V']/2),.001)

    def test_margins(self):
        for r in ROWS:
            for u in 'AB':
                m=r['loops'][u]
                self.assertTrue(m['passed'])
                self.assertEqual(len(m['unity_Hz_PM_deg']),1)
                self.assertEqual(len(m['negative_real_Hz_GM_dB']),1)
                self.assertGreater(m['minimum_phase_deg'],59 if u=='A' else 63)
                self.assertGreater(m['minimum_gain_dB'],21)
        prior=h.read(bind.f.PREV/'evidence/corners.json')['rows']
        minimum=lambda u:min(v['loop']['minimum_phase_deg'] for v in prior if v['unit']==u)
        self.assertLess(min(r['loops']['A']['minimum_phase_deg'] for r in ROWS),minimum('A'))
        self.assertGreater(min(r['loops'][u]['minimum_phase_deg'] for r in ROWS for u in 'AB'),minimum('B'))

    def test_signed_steps(self):
        for row in ROWS:
            for u in ('A','B','bias'):
                self.assertEqual([x['sign'] for x in row['steps'][u]],[1,-1])
                for x in row['steps'][u]:
                    self.assertTrue(x['passed'])
                    self.assertLess(x['settle_us'],50 if u=='A' else 2.4)
                    self.assertLess(x['peak_mV'],15.33 if u=='A' else 11.49)
                    self.assertLess(x['pin7_peak_uA'],394)
        for pos,neg,row in zip(get('baseline')['rows'],CHECK['H_negative'],NOM):
            self.assertEqual(state_of(row),state_of(pos))
            self.assertEqual(state_of(row),state_of(neg))
            for st in ('B','bias'):
                for ref,trial in zip((pos,neg),row['steps'][st]):
                    self.assertLess(trial['peak_mV'],ref['steps'][st]['peak_mV'])
                    self.assertLess(trial['settle_us'],ref['steps'][st]['settle_us'])
                    self.assertGreater(trial['pin7_abs_change_uA'],ref['steps'][st].get(
                        'pin7_abs_change_uA',ref['steps'][st].get('pin7_max_change_uA')))

    def test_convergence(self):
        self.assertEqual(len(CHECK['worst']),6)
        for trial in CHECK['worst']:
            self.assertLess(abs(trial['peak_error_mV']),.001)
            self.assertLess(abs(trial['time_change_us']),.12)
            self.assertTrue(trial['step']['passed'])
        for unit,record in CHECK['fine'].items():
            self.assertLess(record['independent']['max_fraction'],1e-8)
            m=ROWS[record['row']]['loops'][unit]
            self.assertAlmostEqual(record['loop']['minimum_phase_deg'],m['minimum_phase_deg'],delta=.002)
            self.assertAlmostEqual(record['loop']['minimum_gain_dB'],m['minimum_gain_dB'],delta=.006)

    def test_screen(self):
        candidates=get('search')['rows']
        self.assertEqual(len(candidates),28)
        self.assertEqual(len(get('pairs')['rows']),64)
        for r in candidates:
            if r['values'] in ([499,1000,2.2,0],[499,1500,2.2,0],[499,499,.47,0]):
                self.assertFalse(r['array_B']['passed'])
        self.assertEqual(sum(r['values']==[10,267,2.2,0] for r in candidates),1)

    def test_noise(self):
        n=get('noise')
        self.assertEqual(len(n['rows']),8)
        for r in n['rows']:
            for x in r['levels']:
                for i,k in enumerate(n['order']):
                    self.assertLess(x['K_nVrms'][k],x['H_nVrms'][k])
                    variance=sum(v['ohm']*v['integral_Hz'][i] for v in r['transfers'].values())
                    self.assertAlmostEqual(x['K_nVrms'][k],(variance*4*1.380649e-23*(273.15+x['resistor_C']))**.5*1e9,delta=.0001)


if __name__=='__main__':
    unittest.main()

