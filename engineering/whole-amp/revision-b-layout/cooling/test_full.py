"""Cross-check the published +30 mA comparison against the separate simulation records."""
import csv
import hashlib
import json
import math
import re
import unittest

from archive import HERE
from full import REPORT, CASES
from full_input import obtain, check_decks
from full_parts import reservoir


class FullStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data,cls.u,cls.f,cls.bridge,cls.hashes=obtain()
        cls.report=json.loads(REPORT.read_text())
        cls.raw=cls.f['rows']
        cls.text=(HERE/'full.html').read_text()
        with CASES.open() as src:
            cls.table=list(csv.DictReader(src))

    def test_binding_and_pairing(self):
        self.assertEqual(self.report['inputs'],self.hashes)
        self.assertEqual(hashlib.sha256(CASES.read_bytes()).hexdigest(),self.report['full_csv_sha256'])
        self.assertEqual(check_decks(self.f,self.data),336)
        self.assertFalse(self.report['hardware_verified'] or self.report['release'])
        self.assertEqual(len(self.table),464)
        for i,(item,x) in enumerate(zip(self.table,self.raw,strict=True)):
            self.assertEqual(int(item['index']),i)
            self.assertEqual(int(item['source_index']),x['source_index'])
            self.assertAlmostEqual(float(item['U6_out_A']),self.u['loads']['rows'][i]['out_A']['U6']+.03)
            self.assertAlmostEqual(float(item['min_positive_V']),x['positive_V'][0])
        wrong=self.raw.copy()
        wrong[107]=dict(wrong[107],source_index=98)
        with self.assertRaises(AssertionError):
            check_decks(dict(self.f,rows=wrong),self.data)

    def test_hot_row(self):
        # Recover the all-tab values independently from the regulator powers.
        x=self.raw[102]
        w=x['upper_W']
        shared=w['U5']+w['U6']+w['U7']
        target=70.+4.75*w['U4']+.50*shared
        restricted=70.+.50*w['U4']+3.50*shared+4.*w['U6']
        q=self.report['heat']['reconciliation']
        for key,expected in [('target',target),('restricted',restricted)]:
            m=q[key]
            self.assertAlmostEqual(expected,m['lumped_C'])
            self.assertAlmostEqual(expected,self.f['totals']['hot_C'][key])
            self.assertAlmostEqual(m['board_tab_W']+m['board_leads_W'],m['power_W'])
            self.assertAlmostEqual(m['board_tab_W']*m['path_K_W']+m['board_base_C'],m['board_C'])
            self.assertGreater(m['board_leads_W'],0.)
            self.assertAlmostEqual(m['difference_K'],m['base_shift_K']+m['tab_drop_shift_K'])
        self.assertLess(target,97.)
        self.assertGreater(restricted,97.)

    def test_heat_coverage(self):
        for name in ('restricted','target','primary','lower_coupling'):
            prefix=name+('_full_' if name in ('restricted','target') else '_0.2_')
            for tap,n,peak in (('120',224,102),('220',240,443)):
                rows=[q for q in self.table if q['tap']==tap]
                maxima=[max(float(r[prefix+k+'_C']) for k in ('U4','U5','U6','U7')) for r in rows]
                self.assertEqual(len(rows),n)
                self.assertEqual(int(rows[maxima.index(max(maxima))]['index']),peak)
                self.assertEqual(sum(t>97 for t in maxima),48 if (tap,name)==('120','restricted') else 0)
                if name in ('primary','lower_coupling'):
                    m=self.report['heat']['shielded_recalculation'][name]
                    bound=m['independent']['bound_by_tap_C'][tap]
                    self.assertLessEqual(max(maxima),bound+1e-8)
                    self.assertLess(bound,97.)
                    self.assertLess(m['0.2']['all_power_through_tabs'][tap]['peak_C'],97.)
        for k in ('0','25','30','35'):
            self.assertGreater(self.report['pilot'][k]['shielded']['120']['peak_C'],97.)

    def test_ripple_checks(self):
        for ref in ('C201','C208'):
            for n,r in enumerate(self.raw):
                m=r['meter']
                c=m['reservoir'][ref]
                total=c['rms_A']**2*m['esr_ohm']+c['leakage_W']
                self.assertAlmostEqual(float(self.table[n][ref+'_total_W']),total,9)
            q=self.report['ripple'][ref]['full']
            self.assertEqual((q['0.012']['n'],q['0.12']['n']),(128,336))
            self.assertEqual(q['all']['rms_A']['index'],453)
            self.assertEqual(q['all']['total_W']['index'],453 if ref=='C201' else 99)
        with self.assertRaises(AssertionError):
            reservoir(self.raw[453],dict(self.raw[453]['meter'],esr_ohm=.012),'C201')

    def test_tab_bounds(self):
        # Evaluate one peak and each possible rise with scalar sums.
        refs=self.bridge['assignment']
        changes=[]
        def power(q):
            return max(q['steady_W'],.435*q['mean_A']+.019*q['rms_A']**2)
        for r,t in zip(self.u['rectifier']['rows'],self.raw,strict=True):
            changes.append([power(t['meter']['diode'][k])-power(r['diode'][k]) for k in refs])
        for name,m in self.bridge['models'].items():
            result=self.report['diodes']['models'][name]
            prior=next(q for q in m['peak_trials'] if q['trial']=='higher_direct')
            for j,k in enumerate(refs):
                old=prior['ref_peaks'][k]
                gains=m['theta_tab_K_W'][j]
                rises=[sum(r*l for r,l in zip(delta,gains))+.7*delta[j] for delta in changes]
                trial=result['refs'][k]
                self.assertAlmostEqual(old['junction_C']+max(rises),trial['die_upper_C'])
                self.assertAlmostEqual(old['junction_C']+rises[old['index']],trial['die_lower_C'])
                self.assertLessEqual(trial['die_lower_C'],trial['die_upper_C'])
            self.assertLess(result['upper_C']-result['lower_C'],.001)

    def rows(self,name):
        block=self.text.split('<tbody id="'+name+'-rows">')[1].split('</tbody>')[0]
        return [re.findall('<td>(.*?)</td>',row) for row in re.findall('<tr[^>]*>(.*?)</tr>',block)]

    def match(self,row,values):
        for a,b in zip(row,values,strict=True):
            if isinstance(b,str):
                self.assertEqual(a,b)
            else:
                self.assertEqual(float(a),round(b,len(a.partition('.')[2])),(a,b))

    def test_published_supply_and_capacitors(self):
        supply=iter(self.rows('supply'))
        for tap in ('120','220'):
            for name in ('baseline','projection','full'):
                q=self.report['electric'][tap][name]
                keys=('min_positive_V','max_positive_V','min_negative_V','max_negative_V','rms_A','direct_U6_W')
                self.match(next(supply),[q[k]['value'] for k in keys])
        cap=iter(self.rows('ripple'))
        for ref in ('C201','C208'):
            for tap in ('120','220'):
                a,b=[self.report['ripple'][ref][k][tap] for k in ('baseline','full')]
                self.match(next(cap),[a['rms_A']['rms_A'],b['rms_A']['rms_A'],b['rms_A']['index'],
                           a['total_W']['total_W'],b['total_W']['total_W'],b['total_W']['index'],
                           b['raw_span_V']['raw_span_V']])
        for step,listing in zip(('0','25','30','35'),self.rows('pilot'),strict=True):
            q=self.report['pilot'][step]['shielded']['120']
            cap=self.report['ripple']['C201']['pilot'][step]['at_453']
            self.match(listing,[q['max_C']['SK624'],q['max_C']['SK426'],q['peak_C'],
                       cap['rms_A'],cap['total_W'],cap['raw_span_V']])

    def test_published_heat(self):
        groups=self.report['heat']['groups']
        board=iter(self.rows('board'))
        for tap in ('120','220'):
            for key in ('target','restricted'):
                a,b,c=[groups[key][name]['board'][tap] for name in ('baseline','projection','full')]
                self.match(next(board),[a['peak_C'],b['peak_C'],c['max_C']['SK624'],c['max_C']['SK426'],
                           c['peak_C'],c['ref'],c['index'],c['over']])
        ledger=iter(self.rows('ledger'))
        for key in ('target','restricted'):
            m=self.report['heat']['reconciliation'][key]
            for name in ('lumped','board'):
                tab=m['power_W'] if name=='lumped' else m['board_tab_W']
                self.match(next(ledger),[m['device'],m[name+'_base_C'],m['power_W'],tab,
                           m['power_W']-tab,m['path_K_W'],m[name+'_C']])
        bounds=iter(self.rows('limits'))
        for name in ('primary','lower_coupling'):
            v=self.report['heat']['shielded_recalculation'][name]
            for tap in ('120','220'):
                x=v['independent']['bound_by_tap_C'][tap]
                y=v['0.2']['all_power_through_tabs'][tap]['peak_C']
                self.match(next(bounds)[-2:],[math.ceil(1000*k)/1000 for k in (x,y)])
        for name,line in zip(('target-1','target-0.5','shielded-1'),self.rows('diode'),strict=True):
            x=self.report['diodes']['models'][name]
            k=max(x['refs'],key=lambda ref:x['refs'][ref]['die_lower_C'])
            self.match(line,[k,x['old_C'],x['refs'][k]['at_old_peak_tab_C'],
                       math.floor(x['lower_C']*1e5)/1e5,math.ceil(x['upper_C']*1e5)/1e5])


if __name__=='__main__':
    unittest.main()
