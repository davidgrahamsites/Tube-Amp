"""Check the published plug and Power receipts without editing the source boards."""
from math import hypot,sqrt
from xml.etree.ElementTree import fromstring
import unittest
import native as n
import power,service


class Access(unittest.TestCase):
    def test_front(self):
        q,lines,c=service.inspect()
        service.verify(q)
        self.assertEqual(q,n.read(n.D/'lid.json'))
        drawing=service.drawing(q,lines,c)
        self.assertEqual(drawing,(n.D/'lane.svg').read_text())
        self.assertEqual(fromstring(drawing).attrib['role'],'img')
        for key,val in [('JM901',[1,0]),('JM036',[-1,0]),('JM907',[-1,0]),('J1018',[0,1])]:
            self.assertEqual(q['gmstb'][key]['screw'],val)
        for k,v,x in [('J1004','C19',1.),('J1004','C20',0.),('J1008','K1',.5),
                      ('J1018','R915',10.),('JM907','U901',1.5)]:
            self.assertEqual(q['body_cases'][k][v]['mouth_remaining'],x)
        self.assertEqual(set(q['rear_mirror_placements']['JM901']['power_projection']),{'C207','R804'})
        self.assertEqual(q['side']['3.9']['post']['H4']['tray'],[9.75,15.99873,70.9])
        self.assertGreater(q['route']['rear_minimum'][0],1.)
        self.assertGreater(q['route']['check_at_half_step']['side'],1.)
        self.assertLess(q['route']['rear_pair_rows'],0.)
        self.assertTrue(q['route']['exposed_length_upto_termination_unknown'])
        self.assertTrue(all(tuple(row[-1,:2])==(325.,104.)for row in lines.values()))

    def test_power(self):
        q=power.build()
        self.assertEqual(q,n.read(n.D/'power.json'))
        self.assertEqual(q['hash'][:12],'7c8d1b6e07e4')
        self.assertEqual(sum(q['counts'].values()),26)
        self.assertEqual(sum(n0 for t,n0 in q['counts'].items()if t.startswith('G')),11)
        self.assertEqual(sum(len(a)for a in q['slots'].values()),20)
        self.assertEqual(min(v['nonowner_body']for x in q['slots'].values()for v in x),[1.85,'C26'])
        self.assertEqual(q['slots']['JP024'][0]['width'],1.3)
        self.assertAlmostEqual(q['slots']['J1106'][0]['ideal_surface_lower'],1.3+2*hypot(2.11,3.55))
        self.assertEqual(q['slots']['J1109'][0]['gap_to_own_land'],2.68)
        self.assertAlmostEqual(q['nearest_pairs'][0][0],hypot(.13,.1))
        self.assertEqual(q['interfaces']['JP027']['body_checks']['J1104']['overlap_xy'],[0.,.87])
        self.assertEqual(q['film_overlap']['lower'][-1],[2.615,.6])
        self.assertEqual(q['resistors']['R803']['free_each'],[-2.25,-3.,-3.75])
        self.assertEqual(q['resistors']['R804']['holes'][0],[279.,78.5,1.3])
        self.assertEqual(q['j1109']['new_gap'],8.95)
        self.assertLess(q['j1109']['free_before_J1106_removal'],0.)
        self.assertEqual(q['j1109']['free_after_removal'],3.7)
        self.assertAlmostEqual(q['j1109']['c29_max_cylinder_gap'],hypot(184.67-177.8,61.50126-49.39)-11.5)
        self.assertFalse(any(q[k] for k in ('hardware_verified','operation_authorized','release')))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Keep assertion checks on.')
    unittest.main(verbosity=2)
