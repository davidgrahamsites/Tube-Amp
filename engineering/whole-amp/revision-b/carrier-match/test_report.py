"""Compare the four authored tables with the machine receipt, including grouped or reversed rows."""
from html.parser import HTMLParser
import json
from pathlib import Path
import unittest


class Tables(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.tables = {}
        self.cell = None
        self.feed(page)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.table = self.tables.setdefault(dict(attrs)['id'], [])
        elif tag == 'tr':
            self.row = []
        elif tag == 'td':
            self.cell = ''

    def handle_data(self, data):
        if self.cell is not None:
            self.cell += data

    def handle_endtag(self, tag):
        if tag == 'td':
            self.row.append(self.cell.replace('−', '-'))
            self.cell = None
        elif tag == 'tr' and self.row:
            self.table.append(self.row)


def minimum(case):
    return min(case['audio'][side]['margin_mV'] for side in ('low', 'high'))


class Page(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        base = Path(__file__).resolve().parent
        cls.data = json.loads((base / 'evidence/pairing.json').read_text())
        cls.tables = Tables((base / 'index.html').read_text()).tables

    def test_choices(self):
        rows = self.tables['choices']
        for row, setting in zip(rows, self.data['choices'].values(), strict=True):
            self.check_parts(row, setting['parts'])
            audio, rf = setting['audio'], setting['all_DCR']
            self.assertEqual(row[3], ' / '.join(f"{audio[k]['margin_mV']:.2f}" for k in ('low', 'high')))
            self.assertEqual(row[4:], [f"{rf[k]['value']:.3f}" for k in ('winding_mV', 'receiver_uV')])

    def check_parts(self, row, parts):
        def pair(a, b):
            return f'{a:g} / {b:g}'
        self.assertEqual([pair(*parts[:2]), pair(*parts[2:])],
                         [x.replace('Both ', '')+' / '+x[5:] if x.startswith('Both ') else x for x in row[1:3]])

    def test_requests(self):
        requests = {r['id']:r for r in self.data['requests']}
        for kind in ('means','first'):
            for row in self.tables[kind]:
                for i, name in enumerate(row[0].split(', ')):
                    record = requests.pop(name)
                    given, swapped = record['given'], record['swapped']
                    lp, ln, cp, cn = given['parts']
                    self.check_parts(row, [ln, lp, cn, cp] if i else given['parts'])
                    self.assertEqual(row[3], f'{minimum(given):,.2f}' +
                            (f' / {minimum(swapped):,.2f}' if kind == 'means' else ''))
                    self.assertEqual(row[4], ' / '.join(f"{s['all_DCR']['winding_mV']:.3f}"
                                                        for s in (given, swapped)))
        self.assertFalse(requests)

    def test_thermal(self):
        data = self.data['choices']['X2']['by_Hz']
        keys = ('winding_mV','receiver_uV','capacitor_A','choke_mW','switch_mW','pair_mW')
        for row, (f, metrics) in zip(self.tables['thermal'], data.items(), strict=True):
            self.assertEqual(int(row[0])*1000, int(f))
            self.assertEqual(row[1:], [format(metrics[k], '.4f' if k == 'capacitor_A' else '.3f') for k in keys])


if __name__ == '__main__':
    unittest.main()
