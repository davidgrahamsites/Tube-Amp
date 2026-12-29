"""Check the crossing study against the fixed boards, saved physical rules and KiCad controls."""
from itertools import combinations
from math import dist,fsum
import unittest
import numpy as np
from scipy.linalg import expm
import delay

import board
import button_loss
import run_cad

DATA=board.read(board.HERE/'evidence/comparison.json')
BOARDS=DATA['boards']


class Geometry(unittest.TestCase):
    def test_survey(self):
        self.assertFalse(DATA['release'] or DATA['hardware_verified'])
        for p,h in DATA['inputs'].items():
            self.assertEqual(board.digest(board.W/p),h,p)
        checks={'main':(632,13,366,0),'power':(1017,79,568,22),'reverb':(525,41,250,0)}
        for key,b in BOARDS.items():
            self.assertEqual(tuple(b[k]for k in ('tracks','vias','pads','paste_only')),checks[key])
            self.assertEqual(sum(l['tracks']for l in b['layers']),b['tracks'])

    def test_layer_pairs(self):
        best={'main':(179,38,12,8,0),'power':(98,20,4,4,1),'reverb':(140,18,31,15,2)}
        trials=[]
        for key,b in BOARDS.items():
            trial=b['trials'][0]
            self.assertEqual(tuple(trial['remove']),run_cad.PAIRS[key])
            self.assertEqual((trial['count'],len(trial['nets']),trial['overlap'],
                len(trial['shorted_nets']),trial['no_layer']-trial['overlap']),best[key])
            layers={u['layer']:u for u in b['layers']}
            self.assertCountEqual([tuple(r['remove'])for r in b['trials']],
                                  combinations(list(layers)[1:-1],2))
            for r in b['trials']:
                trials.append(r)
                self.assertEqual(sum(layers[l]['tracks']for l in r['remove']),r['count'])
                self.assertEqual(len(r['examples']),r['no_layer'])
                self.assertEqual(set(r['destinations']),set(layers)-set(b['planes'])-set(r['remove']))
                for t in r['examples']:
                    self.assertEqual(set(t['hits']),set(r['destinations']))
                    self.assertTrue(all(h['edge_mm']<h['air_mm']for h in t['hits'].values()))
        self.assertEqual(len(trials),22)
        self.assertEqual(sum(not t['plane_losses']for t in trials),1)
        self.assertEqual(sum(not t['no_layer']for t in trials),4)
        self.assertTrue(all(len(t['plane_losses'])==2 for t in trials if not t['no_layer']))

    def test_local(self):
        paths=[p for b in BOARDS.values()for p in b['hops']]
        self.assertEqual(len(paths),13)
        simple=[r for r in paths if r['simple'] and r['grade']=='process']
        self.assertEqual(len(simple),10)
        self.assertEqual([r['net']for r in simple if any(r['continuous_room'].values())],['DB_CH'])
        result=DATA['corridor']
        self.assertFalse(any(result['front_only']['accessible'].values()))
        self.assertEqual(len(result['cases']),9)
        through,=[r for r in result['cases'] if r['on_board']]
        self.assertEqual(through['net'],'FIVE_FB')
        self.assertTrue(through['quiet'])
        self.assertAlmostEqual(through['lower_mm']**2,22**2+5.625**2,5)
        scan=[x for row in DATA['scan']for x in row['tests']]
        self.assertEqual(tuple(sum(q[k]for q in scan) for k in ('stations','clear','fit')),(5443,2,0))
        self.assertEqual([q['interference']for t in scan for q in t['overlaps']],[['R232','R233']]*2)
        self.assertEqual(len(DATA['wire']),9)
        failures=[sum(bool(q['copper'])for q in x['checks'])for x in DATA['wire']]
        self.assertTrue(all(failures))
        self.assertEqual(sum(failures),17)
        self.assertTrue(all(q['pair_max_mm']<q['min_round_pad_mm'] for q in DATA['wire']))
        self.assertAlmostEqual(max(q['pair_max_mm'] for q in DATA['wire']),1.15112345)
        for row in DATA['link']:
            self.assertIn('Q632',row['occupied'])
            self.assertAlmostEqual(row['pitch_mm']-row['pad_mm'][1]-.5,row['simple_across_mm'])

    def test_bias(self):
        v=DATA['sensitivity']
        self.assertFalse(v['selected'] or v['release'])
        self.assertEqual(len(v['commands']),7)
        q=v['critical']
        self.assertEqual(q['command_V'],0)
        self.assertAlmostEqual(q['emitter_A']*1e6,493.736424,6)
        self.assertAlmostEqual(q['drop_V']*1e6,24.686821,6)
        self.assertAlmostEqual(q['loss_W']*1e9,12.188783,6)
        for r in v['commands']:
            self.assertAlmostEqual(r['drop_V']*(r['R638_A']+r['R637_A']),r['loss_W'],15)

    def test_button(self):
        x=DATA['via_option']
        self.assertFalse(x['projection']['contact']['R304.1'])
        for key,n in [('current',2),('one_via',1)]:
            self.assertEqual(x[key]['vias'],n)
            self.assertTrue(all(x[key]['contact'].values()))
            self.assertEqual(x[key]['clearance_reserve_mm'],.125)
        z=DATA['reference']
        for r in z['current']+[z['trial']]:
            self.assertAlmostEqual(r['distance_mm'],dist(r['signal_mm'],r['ground_mm']),6)
        self.assertGreater(z['trial']['distance_mm'],max(r['distance_mm']for r in z['current']))

    def test_sheet(self):
        rows=button_loss.check()['sample']
        self.assertEqual(len({(r['grid_mm'],*r['ends'])for r in rows}),9)
        for q in rows:
            for key in ('current','one_via'):
                z=q[key]
                self.assertAlmostEqual(z['watts']*1e7,z['mohm'],6)
                self.assertLess(z['residual'],1.e-6)
                self.assertFalse(z['warnings'])
        self.assertAlmostEqual(rows[0]['current']['mohm'],67.470879,6)
        self.assertLess(rows[-3]['change_mohm'],0)
        self.assertGreater(rows[-2]['change_mohm'],0)
        self.assertLess(abs(rows[-1]['change_mohm']),abs(rows[-1]['current']['mohm']-rows[-4]['current']['mohm']))


class Timing(unittest.TestCase):
    def test_terminal_network(self):
        data=delay.check()
        self.assertLess(data['baseline_error_s'],1.e-12)
        self.assertLess(data['replay_error_s'],1.e-12)
        for trial in data['tests']:
            self.assertLess(trial['current']['pair_only_branch_ohm']['input'],0.)
            for key in ('current','one_via'):
                wire=trial[key]
                branch=wire['branch_ohm']
                self.assertEqual(len(wire['pairs_ohm']),3)
                self.assertGreaterEqual(min(branch.values()),0.)
                self.assertLess(wire['residual'],1.e-6)
                for (x,y),r in zip(combinations(delay.copper.LABELS,2),wire['pairs_ohm'],strict=True):
                    self.assertLess(abs(branch[x]+branch[y]-r),1.e-8)

    def test_thresholds(self):
        # Independent matrix exponential at each reported worst point.
        for trial in delay.check()['tests']:
            for record in trial['timing'].values():
                self.assertEqual(record['count'],768)
                self.assertGreater(record['min_s'],-5.83e-9)
                self.assertLess(record['max_s'],-1.69e-9)
                q=record['inputs']
                for key in ('current','one_via'):
                    wire=trial[key]['branch_ohm']
                    delta=(wire['source']+wire['input'])*q['leak_A']
                    conductance=1/np.array([wire['capacitor'],wire['input']+q['Rseries_ohm']])
                    common=sum(conductance)+1/(wire['source']+q['thevenin_ohm'])
                    system=np.outer(conductance,conductance)/common-np.diag(conductance)
                    system/=np.array([q['C_F'],q['Cinput_F']])[:,None]
                    when=record['worst'][key+'_s']
                    state=expm(system*when)@np.full(2,q['initial_V']-q['final_V'])
                    voltage=state[1]+q['final_V']-delta
                    self.assertLess(abs(voltage-q['threshold_V']),2.e-9)


class Native(unittest.TestCase):
    def test_cut(self):
        for key,n,dangling in [('main',56,5),('reverb',54,19),('power',61,15)]:
            receipt=run_cad.verify(key)
            self.assertEqual(receipt['kicad_version'],'10.0.6')
            row=receipt['tests']
            self.assertEqual(row['cut'],dict(opens=n,findings={'via_dangling':dangling}))
            if key=='reverb':
                self.assertEqual(row['direct']['findings']['shorting_items'],1)
                self.assertEqual(row['direct']['findings']['clearance'],2)
                self.assertEqual(row['pad']['findings']['shorting_items'],2)
                self.assertEqual(row['pad']['findings']['courtyards_overlap'],2)
                self.assertEqual(row['pad']['opens'],1)

    def test_tap(self):
        q=run_cad.verify('tap')['tests']
        alt=q['reroute']
        self.assertEqual(alt['findings'],{})
        self.assertEqual(alt['opens'],0)
        for key,item,mm in [('current',q['source'],5.621181),('one_via',alt['inspection'],4.836019)]:
            self.assertAlmostEqual(fsum(u['outside_mm']for u in item['faces'].values()),mm)
            self.assertAlmostEqual(fsum(u['track_mm']for u in item['faces'].values()),
                                   DATA['via_option'][key]['trace_mm'],6)
            self.assertEqual(len(item['active_vias']),DATA['via_option'][key]['vias'])


if __name__=='__main__': unittest.main()
