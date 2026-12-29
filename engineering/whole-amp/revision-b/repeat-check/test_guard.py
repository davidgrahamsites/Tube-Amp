"""Small, in-memory capture challenges. No files are created."""
import json
from hashlib import sha256
from math import exp, inf, nan, sqrt
import unittest
import numpy as np
import guard
import saved
import test_winding

N=3200
S=8


class File:
    def __init__(self,data):
        self.data=data if type(data)==bytes else json.dumps(data).encode()

    def read_bytes(self):
        return self.data


def fixture(hz=50,peak=.4,kind=None):
    # Mark two command intervals. A steady sine isolates the effect of stored history.
    n=(15 if kind=='third' else 11)*N+2*S-(kind=='short')
    phase=np.sin(.13+2*np.pi*hz*np.arange(n)/32000)
    volts=.14*phase
    code=np.rint(abs(phase)*peak*.1/saved.w.LSB).astype(np.int64)
    if kind=='third':code[S+7*N:]=np.rint(abs(phase[S+7*N:])*.32*.1/saved.w.LSB)
    if kind=='seam':
        # Positive mask straddles both joins. Each burst alone stays below the fast limit.
        volts=.14*np.cos(2*np.pi*hz*(np.arange(n)-(S+3*N))/32000)
        code[:]=round(.20*.10/saved.w.LSB)
        code[S+3*N:S+3*N+140]=round(.78*.10/saved.w.LSB)
        code[S+7*N-140:S+7*N]=round(.78*.10/saved.w.LSB)
    if kind=='clip':code[700]=8388607
    if kind=='phase':volts[750]=nan
    if kind=='late':code[S+8*N:]=np.rint(abs(phase[S+8*N:])*.90*.1/saved.w.LSB)
    if kind=='fast':code[S+4*N:S+5*N]=np.rint(abs(phase[S+4*N:S+5*N])*1.20*.1/saved.w.LSB)
    meta=test_winding.config(hz,peak)
    meta['initial_A']=[[.251,.252],[.251,.252]]
    if kind=='warm':meta['initial_A']=[[.31,.32],[.31,.32]]
    if kind=='clock':meta['clock_synchronized']=False
    if kind=='rate':meta['sample_Hz']=31999
    if kind=='state':meta['initial_A'][1][1]=nan
    pins=[[S+3*N,S+4*N],[S+7*N,S+8*N]]
    if kind=='third':pins.append([S+11*N,S+12*N])
    if kind=='width':pins[0][1]-=1
    if kind=='drift':pins[1]=[v+1 for v in pins[1]]
    csv=test_winding.exported(code,volts).encode()
    if kind=='lost':csv=csv.replace(b'\n81,',b'\n80,',1)
    markers={'basis':'Synthetic two-command test','events':pins,'csv_sha256':sha256(csv).hexdigest()}
    if kind=='basis':markers['basis']='unknown'
    if kind=='hash':markers['csv_sha256']='0'*64
    return File(csv), File(meta), File(markers)


def review(files,latch=False,samples=12800):
    return saved.review(*files,retained=latch,period_samples=samples)


def row(**changes):
    spec=dict(previous=False,openings=((.23,.23),(.23,.23)),fast=.33,slow=.25,
              forcing=(.23**2*(1-exp(-.4)),)*2,clock=(32000,50,12800,3200,9600))
    spec.update(changes)
    return guard.compare(**spec)


class Guard(unittest.TestCase):
    def held(self,r):
        self.assertTrue(r['hold'])
        self.assertFalse(any(r[k] for k in ('release','operation_authorized','hardware_verified')))

    def test_equalities(self):
        self.assertFalse(row()['hold'])
        for k,args in [
            ('first opening',dict(openings=((.264,.22),(.22,.22)))),
            ('second opening',dict(openings=((.22,.22),(.22,.264)))),
            ('slow',dict(slow=.275)),('fast',dict(fast=.450)),('prior latch',dict(previous=True)),
            ('fixed opening',dict(forcing=(.264**2*(1-exp(-.4)),)*2)),
            ('next opening',dict(forcing=(.264**2-.23**2*exp(-.4),)*2))]:
            out=row(**args)
            self.held(out)
            self.assertIn(k,out['reasons'])

    def test_bad_bounds(self):
        for args in [dict(previous=None),dict(previous=0),dict(fast=nan),dict(slow=inf),
            dict(forcing=(-.001,0.)),dict(forcing=(0.,)),dict(openings=((.2,.1),)),
            dict(openings=((.2,nan),(.2,.1))),dict(clock=(32000,60,25600,3200,9600)),
            dict(clock=(32000,50,12800,3200,9599)),dict(clock=None),dict(slow=True)]:
            out=row(**args)
            self.held(out)
            self.assertFalse(out['valid'])

    def test_history(self):
        for hz in (50,60):
            files=fixture(hz,.528)
            baseline=saved.inhibit.read(*files)
            self.assertFalse(baseline['latched'])
            out=review(files)
            self.held(out)
            self.assertEqual(out['existing'],baseline)
            q=out['blocks'][0]
            self.assertEqual(q['reasons'],['next opening','fixed opening'])
            self.assertLess(q['history_A'],.264)
            self.assertGreater(q['next_A'],.264)
            final=saved.capture(*files)[1]['segments'][-1]['halves']
            end=max(x['last_A'][1]for x in final.values())
            self.assertAlmostEqual(end,q['next_A'],delta=1e-10)
            print(hz,'Hz, mA',*(round(q[k]*1000,6) for k in ('history_A','next_A','periodic_A','slow_A')))

    def test_original_latch(self):
        quiet=fixture()
        self.assertFalse(review(quiet)['hold'])
        self.held(review(quiet,True))
        self.held(review(quiet,None))
        self.held(review(quiet,False,None))
        self.held(review(quiet,False,25600))
        for kind in ('warm','fast','late'):
            out=review(fixture(kind=kind))
            self.held(out)
            self.assertTrue(out['existing']['latched'])
            self.assertIn('prior latch',out['blocks'][0]['reasons'])

    def test_fast_join(self):
        files=fixture(kind='seam')
        out=review(files)
        self.held(out)
        self.assertFalse(out['existing']['latched'])
        q=out['blocks'][0]
        self.assertEqual(q['reasons'],['fast'])
        historical=saved.capture(*files)[1]['summary']['fast']['peak_range_A'][1]
        self.assertLess(historical,.450)
        self.assertGreater(q['fast_A'],.450)
        print('50 Hz seam mA',historical*1000,q['fast_A']*1000)

    def test_retained_across_blocks(self):
        result=review(fixture(50,.528,'third'))
        self.held(result)
        self.assertFalse(result['existing']['latched'])
        first,second=result['blocks']
        self.assertIn('next opening',first['reasons'])
        self.assertEqual(second['reasons'],['prior latch'])

    def test_bad_files(self):
        for bad in ('clip','phase','lost','basis','hash','rate','clock','state','short','width','drift'):
            result=review(fixture(kind=bad))
            self.held(result)
            self.assertFalse(result['valid'],bad)

    def test_perpetual_state(self):
        for block,rate in [(12800,50),(25600,50),(128000,60)]:
            m=guard.timing(32000,rate,block,3200,9600)
            for initial,peak in ((.263,.230),(.230,.275),(.220,.220)):
                x=initial**2
                q=(1-m)*peak**2
                one,fixed=guard.bound(m,initial,q)
                self.assertAlmostEqual(sqrt(m*x+q),one)
                for _ in range(200):
                    x=m*x+q
                    self.assertLessEqual(sqrt(x),max(initial,fixed)+1e-14)
                self.assertAlmostEqual(sqrt(x),fixed)


if __name__=='__main__':unittest.main()
