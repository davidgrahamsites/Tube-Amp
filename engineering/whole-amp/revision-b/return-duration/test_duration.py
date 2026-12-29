"""Recheck the reviewed cases, physical route and human-readable numbers without another solve."""
from pathlib import Path
import json
import math
import re
import unittest
import compare as c
import resistors
import timing
from estimate import sha,read

HERE=c.HERE
REV=HERE.parent
ROUTE=REV.parent/'return-carrier'/'evidence'/'junctions.json'
SUBSETS=('nominal','thin','wide')


def table(name):
    html=(HERE/'index.html').read_text()
    body=html.split(f'<tbody id="{name}">')[1].split('</tbody>')[0]
    return [[re.sub('<[^>]+>','',cell) for cell in re.findall(r'<td>(.*?)</td>',row)]
             for row in re.findall(r'<tr[^>]*>(.*?)</tr>',body,re.S)]


class Duration(unittest.TestCase):
    def test_actual_copper(self):
        x=read(ROUTE)
        assert len(x['rows'])==6 and '80 C'in x['grade']
        doc=read(HERE/'bracket.json')
        tested=doc['paths_at_80C_ohm']
        self.assertEqual({r['mode']for r in x['rows']},set(SUBSETS))
        for row in x['rows']:
            legs=[z['star_mohm']for z in row['legs'].values()]
            self.assertEqual(len(legs),2)
            a=max(l['driver']+l['from_choke']for l in legs)
            b=sum(l['to_J3']for l in legs)
            self.assertLessEqual(a/1000,tested['full'][0])
            self.assertLessEqual(b/1000,tested['full'][1])
            if row['pitch_mm']==.035:
                for z,measured in zip(tested[row['mode']],(a,b),strict=True):
                    self.assertAlmostEqual(z*1000,measured,places=5)

    def test_control(self):
        for tag in c.TAGS:
            x=read(HERE/(tag+'.json'))
            f=x['fit']
            self.assertLess(abs(f['initial_Vrms']-6.92688149),.00005)
            self.assertEqual(x['results']['checked_cycles'],x['cycles']-17)
            if tag.startswith('bound-'):
                q=x['request']
                sel=c.bracket.NOMINAL
                self.assertEqual(q['copper']['cold_before_ohm'],sel[0]/1.2358)
                self.assertEqual(q['copper']['cold_pair_ohm'],sel[1]/1.2358)
                self.assertEqual(q['Cg_pF'],784.)
                self.assertEqual(q['R4_ohm'],5100)
                self.assertEqual(q['R910_R911_ohm'],[22000,24000])
                self.assertEqual(q['allowance']['fixed'],9100)
                self.assertEqual(q['allowance']['resistor'],[n*60.e-6 for n in (10,10,25,10)])
                for row in x['results']['loads']:
                    v=q['copper']
                    a=row['rms_A']
                    power=(a['positive']**2+a['negative']**2)*v['actual_before_ohm']+a['low']**2*v['actual_pair_ohm']
                    self.assertAlmostEqual(power,sum(w for k,w in row['losses_W'].items()if k.startswith('board_')),places=11)

    def test_envelope(self):
        x=read(HERE/'bracket.json')['grades']
        self.assertLess(x['two']['guard_V'],0)
        self.assertEqual(x['three']['optimal'],784.)
        self.assertEqual(x['three']['centers_pF'],[783.66,784.36])
        out=read(HERE/'comparison.json')
        rows=out['rows']
        for k,v in out['inputs'].items():
            if (HERE/k).exists():self.assertEqual(v,sha(HERE/k))
        y=rows['bound-low']
        z=rows['bound-high']
        lo,hi=c.LIMITS
        pulse=min(a/b for x in c.PULSES['rows'][0]['aligned']for a,b in
             zip(x['pulse']['cycles_14_to_18_V'],c.PULSES['rows'][0]['averaged']['cycles_14_to_18_V'],strict=True))
        self.assertAlmostEqual(y['peak_V']*pulse-lo,y['transfer']['min_ratio_margin_V'])
        last=c.EST['held'][1]['levels'][-1]['Vpk']
        upper=c.OLD[1]['level']['fundamental_Vpk']
        self.assertAlmostEqual(hi-z['peak_V']*last/upper,z['transfer']['linear_margin_V'])
        self.assertGreater(y['transfer']['min_ratio_margin_V'],0)
        self.assertGreater(z['transfer']['fixed_rise_margin_V'],0)
        self.assertLess(y['transfer']['plus_5_10_mohm_V'][1],0)
        a=rows['high-held']
        self.assertEqual(a['cycles'],720)
        self.assertLess(c.EST['held'][1]['minimum_V'],0)
        self.assertGreater(a['least_observed_V'],0)
        self.assertAlmostEqual(a['last_V'],134.00383322572816,places=7)

    def test_current(self):
        rows=read(HERE/'comparison.json')['rows']
        for row in rows.values():
            y=row['load']
            self.assertAlmostEqual(y['normal_A'],.019+.005+y['filter_A']+y['demand_W']/15)
            m=.026+(14.5-12)/6*(.037-.026)
            self.assertAlmostEqual(y['stress_A'],m+.005+y['filter_A']+(y['demand_W']+.2)/14.5)

    def test_orders(self):
        for file,key,items in [('resistors.json','resistors',resistors.ITEMS),('timing-parts.json','timing',timing.ITEMS)]:
            source=json.loads((HERE/file).read_bytes())
            self.assertFalse(any(source[k] for k in ('payment_confirmed','delivery_confirmed','quote','order')))
            self.assertEqual(len(source['offers']),len(items))
            html=(HERE/'index.html').read_text()
            chosen=table(key)
            for row in source['offers']:
                p=row['product']
                item=row['url'].split('/')[-1].split('.')[0]
                name,code,_,_=items[item]
                self.assertEqual((p['productModel'],p['productCode']),(name,code))
                self.assertEqual(row['Guangdong']+row['Jiangsu'],row['total'])
                matched=[r for r in chosen if r[1]==name+code]
                if matched:
                    self.assertIn(f'href="{row["url"]}">{code}</a>',html)
                    n=p['theRatio']
                    self.assertEqual(n,p['convesionRatio'])
                    self.assertTrue(p['productUnsealVendition']=='yes'and p['minBuyNumber']==1)
                    self.assertGreaterEqual(row['total'],n)
                    self.assertEqual(matched[0][3:],[f'{n} / {n}',f'{row["total"]:,}',f'{row["page_price_CNY"]:.4f}'])
            self.assertEqual(len(chosen),len([r for r in source['offers']if any(
                z[1]==r['product']['productModel']+r['product']['productCode'] for z in chosen)]))

    def test_tables(self):
        rows=read(HERE/'comparison.json')['rows']
        entries=table('direct-rows')+table('cu-rows')
        self.assertEqual(len(entries),len(c.TAGS))
        for line,tag in zip(entries,c.TAGS,strict=True):
            r=rows[tag]
            expected=[f'{r["peak_V"]:.6f}',str(r['cycles']),f'{r["last_V"]:.6f}',f'+{r["least_observed_V"]*1000:.3f}']
            self.assertEqual(line[3:],expected)
        self.assertEqual(len(table('pulse-rows')),6)
        self.assertEqual(len(table('timing')),6)
        self.assertEqual(len(table('resistors')),11)


if __name__=='__main__':unittest.main()
