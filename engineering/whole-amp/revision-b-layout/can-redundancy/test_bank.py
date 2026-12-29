"""Check the receipts, independent geometry, physical fault scope and local reader."""
import unittest,math,json
from xml.etree import ElementTree as XML
from bank import E,HERE,guard,digest,read,verify
from compare import compare,tally
from wide import SELECTED,description,segments
from drawing import drawing

class TestBank(unittest.TestCase):
    def test_inventory(self):
        verify()
        self.assertEqual(len(guard()['candidate']),67)
        self.assertFalse(list(HERE.rglob('*.kicad*')))
        for path in ['native','rotated-native','opens','wide-032','wide-040']:
            rec=read(E/(path+'.json'))
            for k in ['release','operation_authorized','hardware_verified']:self.assertFalse(rec[k])
            for key in ['sources','source_hashes','factory']:
                for name,h in rec.get(key,{}).items():self.assertEqual(digest(HERE/name),h)
        self.assertEqual(compare(),read(E/'decision.json'))

    def test_native(self):
        self.assertEqual(SELECTED,.32)
        ids=set()
        for w,file in [(.32,'wide-032'),(.4,'wide-040')]:
            data=read(E/(file+'.json'))
            ids.add(data['native'])
            self.assertEqual(data['neck'],w)
            self.assertEqual(data['drc_exit'],0)
            for k in ['violations','ignored_checks','schematic_parity','unconnected_items']:
                self.assertEqual(data['native_checks'][k],[])
            self.assertEqual(data['parts'],212)
            self.assertEqual(data['vias'],79)
            self.assertEqual(data['track_counts'][-1],1022+len(list(segments(w))))
            self.assertEqual(data['adjacent_count'],30)
            self.assertEqual(data['adjacent_raw_count'],0)
            self.assertTrue(all(v['0.4']for d in data['GND_paths']['local'].values()for v in d['witness'].values()))
        self.assertEqual(len(ids),2)

    def test_width(self):
        for width in (.32,.4):
            result=description(width)
            self.assertGreater(result['after_010_mm'],0)
            self.assertGreaterEqual(min(float(w)for w in result['widths_mm']),.30)
            self.assertGreater(result['gaps']['cathode_mm'],.995)
            self.assertLess(result['thin_total_estimate_mohm'],185)
            resistance=sum(1.724e-8*(1+.00393*60)*(math.dist(a,b)/1000)/(w*.8e-3*30e-6)
                           for _,_,w,a,b in segments(width))
            self.assertAlmostEqual(1000*resistance,result['thin_mohm'],places=7)
        self.assertAlmostEqual(description(.32)['after_010_mm']-description(.40)['after_010_mm'],.04,places=6)
        self.assertGreater(read(E/'decision.json')['comparisons']['long_constant_040_mohm']+67,200)

    def test_faults(self):
        chosen=read(E/'wide-032.json')['branch_faults']
        metrics=tally(chosen)
        self.assertEqual(metrics['trace']['cases'],47)
        self.assertEqual(metrics['trace']['both_keep_a_path'],47)
        self.assertEqual(sum(v['cases']for v in metrics.values()),302)
        self.assertEqual(sum(v['one_loses_all']for v in metrics.values()),22)
        self.assertFalse(any(v['neither_retains_a_path']for v in metrics.values()))
        cap_pins={'C29.1','C29.2','C30.1','C30.2'}
        for group in ('pad','barrel','split','lead'):
            for key in chosen['summary'][group]['lost']:self.assertIn(key.split('/')[0],cap_pins)
        main=next(record for label,record in chosen['trials']['trace'].items() if '(211.5, 56.5)'in label and '(208.5, 56.5)'in label)
        self.assertEqual(main,{'C29':['R501'],'C30':['R546']})
        self.assertEqual(chosen['trials']['body']['R546'],{'C29':['R501'],'C30':['R501']})
        old=read(E/'opens.json')['connection_graph']['previous']
        self.assertEqual(len(old['summary']['trace']['lost']),11)
        self.assertEqual(len(old['summary']['trace']['both_lost']),6)

    def test_reader(self):
        plot=E/'bank.svg'
        self.assertEqual(plot.read_text(),drawing())
        self.assertIn('svg',XML.parse(plot).getroot().tag)
        page=(HERE/'index.html').read_text()
        for x in ('R546.1','R501.1','166.8','0.049','Vocabulary key','evidence/wide-032.json'):
            self.assertIn(x,page)

if __name__=='__main__':unittest.main(verbosity=2)
