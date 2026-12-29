"""Check the authored report and two independent circuit calculations offline."""
from copy import deepcopy
from decimal import Decimal
import json
from math import isclose
import re
import unittest
from review import D, RESULT, price


def read_table(key):
    html = (D/'index.html').read_text()
    body = html.split(f'<tbody id="{key}">')[1].split('</tbody>')[0]
    rows = re.findall(r'<tr[^>]*>(.*?)</tr>',body,re.S)
    return [[re.sub('<[^>]+>', '',cell) for cell in re.findall(r'<td>(.*?)</td>',r,re.S)] for r in rows]


class TestBridge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = json.loads(RESULT.read_text())
        cls.web = json.loads((D/'offers.json').read_text())['offers']

    def test_prices(self):
        rows = read_table('offers')
        self.assertEqual(len(rows),len(self.web))
        for v in self.web:
            code = v['product']['productCode']
            q = self.r['parts'][code]
            row, = [row for row in rows if row[0] == q['part']+code]
            self.assertIn(f'href="{v["url"]}">{code}</a>',(D/'index.html').read_text())
            self.assertEqual(row[3:], [str(q['fit']),f'{q["minimum"]} / {q["step"]}',
                    f'{q["stock"]:,}',f'{q["reference_CNY"]:.4f}',f'{q["factory_pack"]:,}'])
            if code != 'C473362':
                self.assertIsNone(q['stated_at_quantity_CNY'])
        breaks = self.r['parts']['C473362']['breaks_CNY']
        self.assertEqual([Decimal(s) for s in read_table('tiers')[0]],[Decimal(str(t[2])) for t in breaks])
        self.assertEqual([b[:2] for b in breaks],[[1,9],[10,29],[30,99],[100,499],[500,999],[1000,-1]])
        self.assertEqual({k for k,v in self.r['parts'].items() if not v['shown']},{'C280291','C519500'})

    def test_changed_pack(self):
        row = deepcopy(self.web[1])
        row['product']['theRatio'] += 1
        with self.assertRaises(AssertionError):
            price(row,{'code':None})

    def test_four_pairs(self):
        pairs = self.r['TI']['pairs']
        names = self.r['TI']['names']
        for i,(boot,out,c,e) in enumerate(read_table('boot')):
            a,b = map(lambda s:int(s.split()[0]),(boot,out))
            self.assertEqual((boot,out),(f'{a} {names[a-1]}',f'{b} {names[b-1]}'))
            self.assertEqual(pairs[str(a)],b)
            self.assertEqual((c,e),[('C111','C18'),('C119','C17'),('C40','C15'),('C43','C16')][i])
        self.assertEqual(len(read_table('boot')),4)

    def test_pin_orientations(self):
        pins = self.r['TI']['land']['center_mm']
        self.assertEqual(pins[0],[1,-3.7,-4.875])
        for (_,x,y),(_,u,v) in zip(pins[:16],reversed(pins[16:]),strict=True):
            self.assertEqual((-x,y),(u,v))

    def test_contact_states(self):
        status = read_table('contacts')
        for row,q in zip(status,self.r['control']['targets'],strict=True):
            self.assertEqual([row[0]=='Closed',row[1]=='Closed',row[2]=='High',row[3]=='High'],
                            [q['enable_closed'],q['play_closed'],q['sdz'],q['mute']])
        self.assertEqual(sum(t['both_enabled'] for t in self.r['control']['targets']),1)

    def test_control_by_kirchhoff(self):
        values = self.r['control']['extremes']
        pin = values['sdz_closed_V']
        current = pin/32670+50e-6
        command = pin+101000*current
        self.assertAlmostEqual(command+33*(current+command/99000),14.25)
        self.assertAlmostEqual(values['sdz_max_source_uA'], .8e6*(1/33330+1/202000))
        leak = values['mute_closed_uA']*1e-6
        command = .8-101000*leak
        self.assertAlmostEqual(command/33,leak+(15.75-command)/99000)

    def test_falling_supply(self):
        # Solve the falling-rail lag independently with a trapezoid step.
        for r in self.r['drop']['open_mute']:
            x = r['fall_ms']*1000/r['tau_us']
            n = 12000
            err = 0.
            for _ in range(n):
                err = ((1-x/(2*n))*err+15.75/n)/(1+x/(2*n))
            self.assertTrue(isclose(err,r['end_V'],abs_tol=1e-7))
            self.assertEqual(err>.3,r['over_300mV'])


if __name__ == '__main__':
    unittest.main()
