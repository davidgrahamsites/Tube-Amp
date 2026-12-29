"""Check both current increments independently of their shared board postprocessor."""
import csv
import io
from hashlib import sha256
import json
from math import ceil
import re
import unittest

import numpy as np

from archive import HERE, E, W
from network import TABS
from full import REPORT, CASES
from delta import compare, RESULT, TABLE
from delta_sources import RUN, PROBES, step_pairs


def load(p):
    return json.loads(p.read_text())


def worksheet(blob):
    return list(csv.DictReader(io.StringIO(blob.decode())))


def change_contacts(nodes, h, pair, added):
    """Independent nodal update. Replace two sink admittances and four tab branches."""
    def conductance(p,d):
        a,b,m=p
        y=np.zeros((6,6))
        y[:2,:2]=np.array([[b,-m],[-m,a]])/(a*b-m*m)
        for i,(sink,k,increase) in enumerate(zip((0,1,1,1),(3.75,6.,4.,5.75),d),2):
            y[sink,sink]+=1./(k+increase)
            y[i,i]+=1./(k+increase)
            y[i,sink]=y[sink,i]=-1./(k+increase)
        return y
    rise=np.asarray(nodes)-70.
    delta=conductance(pair,added)-conductance((2.,3.5,.5),[0.]*4)
    return np.linalg.solve(np.eye(6)+np.asarray(h)@delta,rise.T).T+70.


class Checks:
    def test_budget(self):
        a=self.summary['return_budget']
        self.assertAlmostEqual(a['base_mA'],59.600421157)
        old,now=a['pilot_10uH'],a['first_54_6p5uH']
        self.assertEqual([old['sample_count'],now['sample_count']],[1,54])
        q=now['at_14_5V_extra_0_2W']['True']
        self.assertAlmostEqual(q['peak_mA'],93.091807102)
        self.assertEqual([q['steps'][s]['over'] for s in ('30','35')],[3,0])
        self.assertAlmostEqual(q['steps']['35']['margin_mA'],1.508614055)
        self.assertAlmostEqual(old['at_14_5V_extra_0_2W']['True']['peak_mA'],93.466655205)
        prior=a['archive_10uH']
        self.assertEqual([prior[k]['sample_count'] for k in ('screen','typical','warm','full')],[18,18,18,54])
        warm=prior['warm']['at_14_5V_extra_0_2W']['True']
        self.assertEqual(warm['test'],'1000-0.7-1-20000-1200')
        self.assertAlmostEqual(warm['peak_mA'],94.43588227)
        self.assertAlmostEqual(warm['steps']['35']['margin_mA'],.164538887)
        self.assertEqual([warm['steps'][s]['over'] for s in ('30','35')],[6,0])
        self.assertEqual(warm['peak_mA'],max(g['at_14_5V_extra_0_2W']['True']['peak_mA']
                                            for g in prior.values()))
        self.assertFalse(self.summary['hardware_verified'] or self.summary['release'])

    def test_rails_and_witness(self):
        by_step=self.summary['by_increment_mA']
        for inc,all_rows in self.raw.items():
            s=by_step[inc]
            for tap in (120,220):
                rows=[r for r in all_rows if r['tap']==tap]
                electric=s['electric'][str(tap)]
                self.assertEqual(electric['rows'],len(rows))
                self.assertAlmostEqual(electric['min_positive_V']['value'],min(x['positive_V'][0] for x in rows))
                self.assertAlmostEqual(electric['max_U6_W']['value'],max(x['upper_W']['U6'] for x in rows))
                for key in ('primary','lower_coupling'):
                    h=s['heat'][key]
                    for change in ('0.0','0.2'):
                        p=h[change]['board'][str(tap)]
                        z=p['at_peak_C']
                        for j,(name,k) in enumerate(zip(TABS,(3.75,6.,4.,5.75))):
                            path=z['SK624' if j==0 else 'SK426']+p['flows'][name]*(k+float(change))
                            self.assertAlmostEqual(path,z[name])
                        self.assertLess(h[change]['checks']['project_delta_K'],1.e-7)
                        self.assertLess(h[change]['checks']['node_residual_W'],1.e-7)
                    self.assertLess(h['interval']['bound_by_tap_C'][str(tap)],97)
                    self.assertEqual(h['interval']['controlling_coefficient']['increment_mA'],int(inc))
                    for z in h['crossings'][str(tap)].values():
                        if z['crossing'] is not None:
                            self.assertEqual((z['increment_mA'],z['tap_V']),(int(inc),tap))
                            self.assertGreater(min(z['above_K'],z['below_K']),0.)
                        else:
                            self.assertLess(z['endpoint_peak_C'],97.)

    def test_nodes(self):
        h=load(E/'sink-ports.json')['models']['shielded']['H']
        self.assertEqual([int(v['index']) for v in self.table],[v['index'] for v in self.raw['35']])
        def nodes(prefix):
            return np.array([[float(row[prefix+'_'+k+'_C']) for k in ('SK624','SK426',*TABS)]
                             for row in self.table])
        original=nodes('restricted_full')
        for key in ('primary','lower_coupling'):
            trial=self.summary['trial']
            pair=trial['pairs_K_W'][key]
            test=change_contacts(original,h,pair,[.2]*4)
            np.testing.assert_allclose(test,nodes(key+'_0.2'),rtol=0,atol=1.e-7)
            interior=(np.array(pair)+trial['checked_intervals_lower_K_W'])/2
            varied=change_contacts(original,h,interior,[.1,.2,.05,.03])
            q=self.summary['by_increment_mA']['35']['heat'][key]
            for tap in ('120','220'):
                mask=np.array([r['tap']==tap for r in self.table])
                self.assertLessEqual(max(test[mask,2:].max(),varied[mask,2:].max()),
                                     q['interval']['bound_by_tap_C'][tap]+1.e-7)

    def test_identical_power(self):
        for inc,records in self.raw.items():
            h=self.summary['by_increment_mA'][inc]['heat']['restricted']
            for tap,p in h['same_row'].items():
                row,=[q for q in records if q['index']==p['index']]
                self.assertEqual(p['digest'],row['digest'])
                self.assertEqual(p['source_index'],row['source_index'] if 'source_index' in row else row['index'])
                self.assertEqual(p['all_tabs']['rows_over'],p['board']['rows_over'])
                self.assertEqual(len(p['board']['rows_over']),h['0.0']['board'][tap]['over'])
                w=row['upper_W']
                t=70+.5*w['U4']+3.5*sum(w[k] for k in ('U5','U6','U7'))
                self.assertAlmostEqual(p['all_tabs']['U6_C'],t+4*w['U6'])
                self.assertAlmostEqual(p['board']['U6_C'],p['board']['SK426_C']+4*p['board_U6_tab_W'])
                self.assertAlmostEqual(p['difference_K'],p['cooler_base_K']+4*p['board_U6_lead_W'])
                self.assertAlmostEqual(p['board_U6_tab_W'],h['0.0']['board'][tap]['flows']['U6'])


class Pilot(Checks,unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rows=load(E/'carrier-supply.json')['rows']
        cls.raw={s:sorted([r for r in rows if r['increment_mA']==int(s)],key=lambda r:r['index'])
                 for s in ('30','35')}
        cls.summary,blob=compare(True)
        cls.table=worksheet(blob)

    def test_pilot(self):
        self.assertEqual(len(self.table),8)
        self.assertEqual({int(r['index']) for r in self.table},PROBES)
        q=self.summary['by_increment_mA']['35']
        self.assertAlmostEqual(q['direct']['min_positive_V'],16.01338128)
        self.assertAlmostEqual(q['direct']['shielded_peak_C'],100.24468394)
        self.assertEqual(q['direct']['shielded_over'],3)


class Complete(Checks,unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw={k:load(path)['rows'] for k,path in (('30',E/'carrier-full.json'),('35',RUN))}
        cls.summary=load(RESULT)
        cls.table=worksheet(TABLE.read_bytes())

    def test_manifest(self):
        self.assertEqual(len(self.table),464)
        self.assertEqual(len({x['source_index'] for x in self.table}),336)
        for key,digest in self.summary['inputs'].items():
            self.assertEqual(sha256((W/key).read_bytes()).hexdigest(),digest,key)
        for inc,path in [('30',CASES),('35',TABLE)]:
            self.assertEqual(self.summary['by_increment_mA'][inc]['csv_sha256'],sha256(path.read_bytes()).hexdigest())
        earlier=load(REPORT)['heat']['shielded_recalculation']
        for k in ('primary','lower_coupling'):
            current=self.summary['by_increment_mA']['30']['heat'][k]
            self.assertEqual(current['interval'],earlier[k]['independent'])

    def test_bad_pair(self):
        record=load(RUN)
        base=dict(rows=self.raw['30'])
        p={r['index']:r for r in load(E/'carrier-supply.json')['rows'] if r['increment_mA']==35}
        i=107
        for updates in (dict(source_index=98),dict(index=12),dict(increment_mA=30),dict(U6_out_A=.123)):
            altered=list(record['rows'])
            altered[i]=dict(altered[i],**updates)
            with self.assertRaises(AssertionError):
                step_pairs(base,dict(record,rows=altered),p)

    def test_restricted(self):
        rows=[]
        for v in self.summary['by_increment_mA'].values():
            compare=v['heat']['restricted']['same_row']
            p=compare['120']
            rows.append(p['board']['rows_over'])
            self.assertEqual((p['index'],p['source_index'],p['line_V']),(102,102,132.))
            self.assertEqual(len(rows[-1]),48)
            self.assertEqual(p['board']['distinct_decks_over'],32)
            self.assertEqual(p['board']['over_by_device'],dict(U4=32,U5=0,U6=48,U7=48))
            self.assertEqual(p['all_tabs']['over_by_device'],dict(U4=43,U5=0,U6=48,U7=48))
            self.assertEqual(compare['220']['index'],443)
            self.assertEqual(compare['220']['board']['rows_over'],[])
        self.assertEqual(rows[0],rows[1])
        self.assertAlmostEqual(p['all_tabs']['U6_C'],101.68794015577411)
        self.assertAlmostEqual(p['board']['U6_C'],100.24468394144961)

    def test_all_rows(self):
        rows=self.raw['35']
        for item,q in zip(self.table,rows,strict=True):
            self.assertEqual(int(item['source_index']),q['source_index'])
            self.assertEqual(int(item['increment_mA']),35)
            for k in ('C201','C208'):
                p=q['meter']['reservoir'][k]
                estimate=p['rms_A']**2*q['meter']['esr_ohm']+p['leakage_W']
                self.assertAlmostEqual(float(item[k+'_total_W']),estimate,9)
        for tap,count in [('120',224),('220',240)]:
            selected=[item for item in self.table if item['tap']==tap]
            self.assertEqual(len(selected),count)
            highs=[max(float(row['restricted_full_'+k+'_C']) for k in TABS) for row in selected]
            group=self.summary['by_increment_mA']['35']['heat']['restricted']['0.0']['board'][tap]
            self.assertEqual(sum(x>97 for x in highs),group['over'])
            self.assertAlmostEqual(max(highs),group['peak_C'])


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=load(RESULT)
        cls.steps=cls.report['by_increment_mA']
        cls.page=(HERE/'step35.html').read_text()

    def check_rows(self,name,expected):
        table=self.page.split('<tbody id="'+name+'">')[1].split('</tbody>')[0]
        rows=re.findall('<tr[^>]*>(.*?)</tr>',table)
        for row,values in zip(rows,expected,strict=True):
            for shown,number in zip(re.findall('<td>(.*?)</td>',row),values,strict=True):
                decimals=len(shown.partition('.')[2])
                self.assertEqual(shown,format(number,'.'+str(decimals)+'f'))

    def test_return_table(self):
        b=self.report['return_budget']
        ten=b['archive_10uH']
        items=[b['pilot_10uH'],ten['screen'],ten['typical'],ten['warm'],ten['full'],b['first_54_6p5uH']]
        values=[]
        for row in items:
            v=row['at_14_5V_extra_0_2W']
            steps=v['True']['steps']
            values.append([row['sample_count'],v['False']['peak_mA'],v['True']['peak_mA'],
                           steps['30']['over'],steps['35']['over'],steps['35']['margin_mA']])
        self.check_rows('draw',values)

    def test_electrical_and_heat_tables(self):
        electric=[]
        ledger=[]
        for tap in ('120','220'):
            for inc in ('30','35'):
                step=self.steps[inc]
                electric.append([step['electric'][tap][k]['value'] for k in (
                    'min_positive_V','min_negative_V','U6_margin_V','max_winding_A','max_U6_W')])
                p=step['heat']['restricted']['same_row'][tap]
                ledger.append([p['all_tabs']['SK426_C'],p['U6_W'],p['all_tabs']['U6_C'],
                               p['board']['SK426_C'],p['board_U6_tab_W'],p['board']['U6_C']])
        self.check_rows('electric',electric)
        self.check_rows('paths-table',ledger)

    def test_cooling_tables(self):
        sinks=[]
        bounds=[]
        for key in ('restricted','earlier','primary','lower_coupling'):
            h=self.steps['35']['heat'][key]
            for tap in ('120','220'):
                simple=h['0.0']['all_tabs'][tap]
                base,added=[h[i]['board'][tap] for i in ('0.0','0.2')]
                sinks.append([simple['peak_C'],base['peak_C'],added['peak_C'],base['over'],added['over']])
            if 'interval' in h:
                for inc in ('30','35'):
                    z=self.steps[inc]['heat'][key]['interval']
                    bounds.append([ceil(z['bound_by_tap_C'][k]*1000)/1000 for k in ('120','220')])
        self.check_rows('sinks-table',sinks)
        self.check_rows('bounds',bounds)
        primary=self.steps['35']['heat']['primary']['crossings']
        for limits in primary.values():
            for entry in limits.values():
                if entry['crossing'] is not None:
                    self.assertIn(f"{entry['crossing']:.3f} · {entry['limiting']}",self.page)
        old=(HERE/'full.html').read_text()
        self.assertIn('href="step35.html"',old)
        self.assertNotIn('Only the baseline and +30 mA',old)


if __name__=='__main__':
    unittest.main()
