"""Check the authored tables against the offline receipt and original offer fields."""
from copy import deepcopy
from decimal import Decimal
from html.parser import HTMLParser
import json
from math import hypot
import unittest
from review import D, RESULT, pack


class Tables(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables = {}
        self.block = None
        self.cell = None

    def handle_starttag(self, tag, attrs):
        if tag == 'tbody':
            self.block = dict(attrs).get('id')
            if self.block:
                self.tables[self.block] = []
        if self.block and tag == 'tr':
            self.tables[self.block].append([])
        if self.block and tag == 'td':
            self.cell = ''

    def handle_data(self, value):
        if self.cell is not None:
            self.cell += value

    def handle_endtag(self, tag):
        if tag == 'tbody':
            self.block = None
        if self.block and tag == 'td':
            self.tables[self.block][-1].append(self.cell.strip())
            self.cell = None


class TestReport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.screen = json.loads(RESULT.read_text())
        cls.offers = json.loads((D/'offers.json').read_text())['offers']
        cls.html = (D/'index.html').read_text()
        parse = Tables()
        parse.feed(cls.html)
        cls.tables = parse.tables

    def test_packs_and_prices(self):
        rows = self.tables['offers']
        self.assertEqual(len(rows), 7)
        self.assertEqual(len(self.offers), len(rows))
        for listing in self.offers:
            key = listing['product']['productCode']
            record = self.screen['parts'][key]
            row, = [r for r in rows if r[0].endswith(key)]
            self.assertIn(record['part'], row[0])
            self.assertIn(f'href="{listing["url"]}">{key}</a>', self.html)
            self.assertEqual(row[2], f'{record["minimum_pcs"]} / {record["step_pcs"]}')
            self.assertEqual(row[3], f'{listing["Guangdong"] + listing["Jiangsu"]:,}')
            self.assertEqual(Decimal(row[4]), Decimal(str(listing['page_price_CNY'])))
            self.assertEqual(int(row[5]), record['pack_to_cover_two'])
            total = Decimal(row[4])*int(row[5])
            self.assertEqual(row[6], f'{total:.4f}' if record['enough_shown'] else '—')
        available = [p for p in self.screen['parts'].values() if p['enough_shown']]
        self.assertEqual(len(available), 4)
        self.assertTrue(all(p['minimum_pcs'] > 1 for p in available))

    def test_inconsistent_pack_and_missing_stock(self):
        p = deepcopy(next(row for row in self.offers if row['total'] > 0))
        p.update(total=0, Guangdong=0, Jiangsu=0)
        self.assertFalse(pack(p)['enough_shown'])
        p['product']['theRatio'] += 1
        with self.assertRaises(AssertionError):
            pack(p)

    def test_bias_examples(self):
        rows = self.tables['bias-values']
        self.assertEqual(len(rows), 3)
        for row, source in zip(rows, self.screen['selection']['ceramic'], strict=True):
            factor = 1 - 7.5 / source['rated_V']
            numbers = [680*factor,748*factor,680/factor,693.6/factor,666.4/factor]
            self.assertEqual(row, [f'{source["rated_V"]} V']+[f'{n:.2f}' for n in numbers])

    def test_per_leg_envelopes(self):
        rows = self.tables['stress']
        self.assertEqual([r[0] for r in rows], ['20','1,000','20,000'])
        for row in rows:
            data = self.screen['stress']['by_audio_Hz'][row[0].replace(',','')]
            fields = ('lower_V','upper_V','audio_Arms','combined_Arms','combined_triangle_A')
            self.assertEqual(row[1:], [f'{data[k][k]:.{p}f}'
                                     for k,p in zip(fields,(4,4,6,5,4),strict=True)])
            rms = data['combined_Arms']
            current = hypot(rms['audio_Arms'],rms['carrier_Arms'])
            self.assertAlmostEqual(current**2*10, rms['heat_at_10_mohm_mW'])
            self.assertAlmostEqual(data['lower_V']['lower_V']+data['upper_V']['upper_V'],15)


if __name__ == '__main__':
    unittest.main()
