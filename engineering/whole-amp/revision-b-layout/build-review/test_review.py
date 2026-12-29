"""Negative controls for the fitted-set joins. Never mutate the project or its evidence."""
import copy,unittest
from inventory import *
from fabrication import compare,constraints
class Tests(unittest.TestCase):
    def test_wrong_contact(self):
        sample=copy.deepcopy(self.geo)
        sample['reverb']['parts']['JR7']['pins']['1']='GND'
        with self.assertRaises(AssertionError):fittings(sample)
    def test_wrong_value(self):
        sample=copy.deepcopy(self.geo)
        sample['main']['parts']['R21']['value']='100k'
        with self.assertRaises(AssertionError):fittings(sample)
    def test_two_r605(self):
        items=fittings(self.geo)[2]
        r=next(x for x in items if x['ref']=='R605')
        with self.assertRaises(AssertionError):costing(items+[r])
    def test_plating(self):
        sample=copy.deepcopy(self.geo['power'])
        sample['holes'][0][1]=not sample['holes'][0][1]
        with self.assertRaises(AssertionError):compare(self.project/'power/drl',sample)
    def test_slot(self):
        sample=copy.deepcopy(self.geo['main'])
        slot=next(r for r in sample['holes'] if r[-1]!=r[-2])
        slot[-2],slot[-1]=slot[-1],slot[-2]
        with self.assertRaises(AssertionError):compare(self.project/'main/drl',sample)
    def test_trace(self):
        sample=copy.deepcopy(self.geo['reverb'])
        sample['tracks'][0][2]=.1
        with self.assertRaises(AssertionError):constraints('reverb',sample)
    def test_missing_pin(self):
        sample=copy.deepcopy(self.geo['power'])
        del sample['parts']['R550']['pins']['1']
        with self.assertRaises(AssertionError):analyze('power',sample,self.project,read(E/'strict.json')['power'])
def verify(project,geo):
    Tests.geo=geo
    Tests.project=project
    status=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    assert status.wasSuccessful() and status.testsRun==7
