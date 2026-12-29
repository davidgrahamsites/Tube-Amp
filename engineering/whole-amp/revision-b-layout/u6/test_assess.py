"""Verify current accounting, stage identity, independent thermal columns and report tables."""
from hashlib import sha256
import re
import unittest
from unittest.mock import patch

from capture import HERE, load
from cases import carrier, evaluate
from direct import replay
from study import COOLING, DEVICES, match

class StudyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.hashes = load()
        cls.report, cls.rows = evaluate(cls.data)
        cls.trials = {round(r['increment_A']*1000, 7): r for r in cls.report['trials']}
        cls.projections = {(r['index'], round(r['extra_A']*1000, 7)): r for r in cls.rows}

    def test_sources(self):
        for file, key in self.hashes.items():
            self.assertEqual(sha256((HERE.parents[1]/file).read_bytes()).hexdigest(), key)
        self.assertEqual(len(self.rows), 14*464)
        self.assertEqual(len(self.projections), len(self.rows))
        self.assertEqual(self.report['baseline']['unique_decks'], 336)

    def test_same_case_and_exactly_one_load(self):
        for row in self.rows:
            n = row['index']
            a = self.data['loads']['rows'][n]
            self.assertAlmostEqual(row['IP_A'] - a['raw_A']['IP'], row['extra_A'], places=11)
            self.assertAlmostEqual(row['U6_out_A'] - a['out_A']['U7'] - a['preload_U6_A'],
                                   self.data['budget']['available_A'] + row['extra_A'], places=11)
            self.assertEqual(row['IN_A'], a['raw_A']['IN'])
        with patch.dict(self.data['pickup']['rows'][61], prior_deck='wrong'):
            with self.assertRaises(AssertionError):
                match(self.data, 61)
        load = self.data['loads']['rows'][61]
        with patch.dict(load['out_A'], U6=load['out_A']['U6']+load['extra_U6_A']):
            with self.assertRaises(AssertionError):
                match(self.data, 61)

    def test_zero_recovers_all_networks(self):
        for n, q in enumerate(self.data['limits']['rows']):
            row = self.projections[n, 0]
            self.assertEqual(row['pmin_V'], q['positive_V'][0])
            self.assertEqual(row['U6_W'], q['upper_W']['U6'])
            for name in COOLING:
                for k in DEVICES:
                    self.assertAlmostEqual(row[name+'_'+k+'_C'], self.data[name]['cases'][n]['j_C'][k])

    def test_budget(self):
        four = carrier(self.data)
        self.assertAlmostEqual(four[1]['increment_A'], .021782900714783116)
        self.assertAlmostEqual(four[3]['increment_A'], .03386623404811645)
        self.assertLess(self.trials[20]['spare_at_14_5_V_W']['right_off_plus_200mW'], 0)
        self.assertGreater(self.trials[25]['spare_at_14_5_V_W']['right_off_plus_200mW'], 0)
        self.assertLess(self.trials[30]['spare_at_14_5_V_W']['right_on_plus_200mW'], 0)
        self.assertGreater(self.trials[35]['spare_at_14_5_V_W']['right_on_plus_200mW'], 0)
        with patch.dict(self.data['carrier']['record']['cycles'][0], output_W=1.):
            with self.assertRaises(AssertionError):
                carrier(self.data)

    def test_project_floor_is_distinct_from_regulation(self):
        low = self.projections[61, 25]
        self.assertAlmostEqual(low['pmin_V'], 16.095448658686614 - .025*(16.12386095743872-16.095448658686614)/.012)
        self.assertAlmostEqual(low['U6_margin_V'], low['pmin_V'] - (15.37394745 + .55))
        self.assertEqual(self.trials[60]['electrical_misses'], {'pmin_V':[60, 61, 68, 69]})
        self.assertGreater(self.trials[60]['minima']['U6_margin_V'], 0.)
        self.assertLess(self.trials[40]['minima']['pmin_V']-16, .001)

    def test_power_and_cooling(self):
        row = self.projections[102, 25]
        watts = 24.77068499754152*(row['U6_out_A'] + .0105) - 14.5*row['U6_out_A']
        self.assertAlmostEqual(row['U6_W'], watts)
        base = self.projections[102, 0]
        self.assertAlmostEqual(row['target_U6_C'] - base['target_U6_C'],
                               row['U6_added_W']*5.582792555333542 + row['U7_added_W']*1.786233633347431)
        for t in self.trials.values():
            self.assertEqual(t['cooling']['target']['over_limit'], 0)
            self.assertEqual(t['cooling']['shielded']['over_limit'], 48)
            self.assertEqual(t['bands']['220_tap']['shielded_misses'], 0)
            self.assertEqual(t['idle_10_42_mA_extra']['count'], 128)
        self.assertEqual({r['line_V'] for r in self.rows if r['shielded_peak_C']>97}, {132.})

    def test_direct(self):
        result = replay(self.data, self.rows)
        self.assertGreaterEqual(len(result['rows']), 32)
        self.assertAlmostEqual(result['summary_by_mA']['25']['min_positive_V'], 16.03678630056)
        for t in result['rows']:
            if t['increment_mA'] == 0:
                self.assertLess(abs(t['positive_minus_projection_V']), 1.e-6)
                self.assertLess(max(map(abs, t['added_sources_W'].values())), 1.e-6)

    def test_direct_table(self):
        calculated = replay(self.data, self.rows)['summary_by_mA']
        html = (HERE/'index.html').read_text()
        body = html.split('<tbody id="points">')[1].split('</tbody>')[0]
        markup = re.findall(r'<tr>(.*?)</tr>', body)
        self.assertEqual(len(markup), len(calculated))
        for text in markup:
            actual = [float(x) for x in re.findall(r'>([.\d]+)<', text)]
            r = calculated[str(int(actual[0]))]
            self.assertEqual(actual[1], round(r['min_positive_V'], 6))
            values = (1000*r['min_U6_margin_V'], r['rms_A'], r['max_U6_W'], r['target_U6_C'],
                      r['target_peak_C'], r['shielded_peak_C'])
            self.assertEqual(actual[2:], [round(v,3) for v in values])

    def test_printed_table(self):
        html = (HERE/'index.html').read_text()
        body = html.split('<tbody id="projections">')[1].split('</tbody>')[0]
        markup = re.findall(r'<tr>(.*?)</tr>', body)
        self.assertEqual(len(markup),len(self.data['trials']['increment_mA']))
        for ma, tr in zip(self.data['trials']['increment_mA'], markup):
            row = self.trials[ma]
            tc = row['cooling']['target']
            sc = row['cooling']['shielded']
            vals = [ma, row['allocation_A']*1000., (row['minima']['pmin_V']-16.)*1000.,
                    row['minima']['U6_margin_V']*1000., row['maxima']['rms_A'], row['maxima']['U6_W'],
                    tc['junction_C']['U6'], tc['peak_C'], sc['peak_C'], sc['U6_over']]
            actual = [float(x.replace('−','-')) for x in re.findall(r'>([+−.\d]+)<', tr)]
            self.assertEqual(actual, [round(v,3) for v in vals])


if __name__ == '__main__':
    unittest.main()
