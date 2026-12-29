"""Offline acceptance checks for the shunt comparison. No new catalog requests."""
from decimal import Decimal
from math import prod
import unittest

import drift
import review


class TestScreen(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ratings = review.read(review.HERE / 'ratings.json')
        cls.output = review.read(review.RESULT)
        cls.key = cls.output['selected_for_comparison']
        cls.cases = cls.output['gain'][cls.key]
        cls.report = (review.HERE / 'index.html').read_text()

    def test_decimal_signs(self):
        factors = [Decimal(x) for x in ('.0075','.001125','.002','.002')]
        for mode in ('fit','raw','solder'):
            for index, sign in enumerate((-1,1)):
                check = prod(1+sign*x for x in factors)
                self.assertAlmostEqual(self.cases[mode]['factor'][index],float(check),places=14)
            factors.append(Decimal('.001'))

    def test_hold_at_equality(self):
        data = self.ratings
        row = drift.gain_case(data, data['parts'][0], 'fit', 15, self.cases['fit']['gain'])
        self.assertFalse(row['below_ceiling'])
        self.assertFalse(self.cases['solder']['within_target'])
        self.assertFalse(self.output['gain']['PCSR2512DR100N6_15']['raw']['below_ceiling'])
        for row in self.cases.values():
            self.assertEqual(row['gain_below_400ms_bracket'],{'220-512':True, '242-128':False})
        self.assertFalse(any(self.output[k] for k in ('hardware_verified','release','order')))

    def test_power_limits(self):
        for temp, watts in ((-55,1.),(70,1.),(95,.75),(170,0.)):
            self.assertEqual(drift.power_limit(self.ratings,temp), watts)
        for temp in (-56,171):
            with self.assertRaises(ValueError):
                drift.power_limit(self.ratings,temp)
        row = self.output['stress'][self.key]
        self.assertLess(row['no_clip_screen_A'], 3)
        self.assertGreater(row['max_shunt_drop_V'], .300)
        self.assertLess(row['layout_max_equivalent_uohm'],200)
        self.assertLess(row['current_by_terminal_C']['95']['continuous_A'],3)
        self.assertLess(max(k['upper_input_equivalent_V'] for k in row['source_inputs'].values()),.3)

    def test_interval_integrals(self):
        for trace in self.output['heat'].values():
            energy = sum(trace[s]['energy_J'] for s in ('overload_1','recovery_1','overload_2','recovery_2'))
            self.assertAlmostEqual(energy,trace['repeated']['energy_J'],places=12)

    def test_reader_values(self):
        for row in self.cases.values():
            for x in row['factor']:
                self.assertIn(f'{x:.6f}', self.report)
            self.assertIn(f"{100*row['gain']:.4f}%", self.report)
            for v in row['reserve_A_at_4s'].values():
                self.assertIn(f'{v*1000:.3f} mA', self.report)
        for item in review.read(review.HERE/'evidence/mainland.json')['offers']:
            for value in (item['url'], item['product']['productModel'], item['product']['productCode'],
                          f"{item['Guangdong']:,}"):
                self.assertIn(value,self.report)
        for v in self.output['heat'].values():
            self.assertIn(f"{v['repeated']['mean_W']*1000:.2f} mW",self.report)
            self.assertIn(f"{v['repeated']['energy_J']*1000:.2f} mJ",self.report)


if __name__ == '__main__':
    unittest.main()
