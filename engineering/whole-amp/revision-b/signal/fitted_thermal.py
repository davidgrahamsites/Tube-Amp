"""Run fixed-calibration overload and copper loss on the revised loose transformer readings."""
import sys
from pathlib import Path
import json
import platform
from hashlib import sha256
from unittest.mock import patch
import numpy as np
import temperature_transfer as tt
from temperature_transfer import Allowance,m,make,drift,rm,ft,sha,read,E,asdict

PRECISION=Allowance(timing=.001,divider=.0006,resistor=.0006,fixed=7500.,pot=1000.)
ASSEMBLED=Allowance(timing=.0005,divider=.0006,resistor=.0006,fixed=7500.,pot=1000.,stray_pF=0.)
TRIALS={'prior':Allowance(),'matched':PRECISION,'assembled':ASSEMBLED}
VALUES=m.POPS


def digest(q):
    return sha256(json.dumps(q,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def simulate(deck,adjust,data,hz,n):
    case=dict(data['scenario'],hz=hz,group='T05 hot trial',adjust=adjust,n=n)
    raw={}
    def probe(*args,**kwargs):
        t,w,d,engine=m.ORIG(*args,**kwargs)
        when=(17.+np.arange(8192)/8192)/hz
        assert t[0]<=when[0]<=when[-1]<=t[-1]
        for label,a,b in [('low','fp','aftercu'),('high','winding','port')]:
            r=adjust['R'+label+'copper']
            value=np.interp(when,t,w[a]-w[b])/r
            raw[label]=dict(ohm=r,rms_A=float(np.mean(value**2)**.5),watt=float(r*np.mean(value**2)))
        return t,w,d,engine
    with patch.object(rm.trial,'run_waveform',probe):
        x=ft.joint.ol.process(deck,case)
    lo,hi=x['window_Vpk']
    amp=x['JR1']['fundamental_Vpk']
    assert abs(min(amp-lo,hi-amp)-x['signed_margin_V'])<1.e-8
    old=raw['low']['watt']*raw['low']['ohm']/.5+raw['high']['watt']
    assert abs(old-x['estimated_copper_W'])<1.e-8
    return dict(peak_V=amp,margin_V=x['signed_margin_V'],harmonics_percent=x['JR1']['harmonics_2to10_percent'],
            last_cycle_change_V=x['JR1']['last_cycle_change_V'],peak_high_A=x['peak_high_A'],
            primary_leg_A=x['primary_leg_Arms'],winding=raw,winding_W=sum(r['watt'] for r in raw.values()),
            limits_V=[lo,hi],transient_hash=x['transient_sha256'],step_s=x['last_max_step_s'],solver=x['solver'])


def dependencies():
    files=[Path(q.__file__) for q in [tt,m,ft,rm,m.pair,m.center,ft.joint.ol,rm.trial]]
    files.extend([Path(__file__),E/'loose-match.json',*[ft.joint.OUT/f'joint-lc-{n}.json' for n in (6,32,33)]])
    return {p.name:sha(p) for p in files}


def readings():
    fb={r['id']:r for r in read(Path('brain/feedback/events.json'))['events']}
    subset={k:fb[k]['quote'] for k in tt.SOURCES}
    assert 'FB-412' not in subset
    assert '164.1' in subset['FB-407'] and '166.9' in subset['FB-408'] and '.9' in subset['FB-410']
    assert '.6' in subset['FB-414']
    return subset


def request(kind,pf,cf,cg,high,low,side,hz,rise,steps):
    pair=(tuple(cf),tuple(cg))
    assert pf in VALUES and high in (*tt.HIGH,164.,166.) and low in tt.LOW
    assert hz in tt.HERTZ and side in (0,1) and rise in (0.,30.,60.) and steps in (1200,2400)
    assert all(all(0<k<=2500 for k in q) for q in pair) and min(len(p) for p in pair)>0
    return dict(plan=kind,allowance=asdict(TRIALS[kind]),pf=pf,parts=pair,high=high,low=low,edge=side,
                hz=hz,rise=rise,steps=steps)


class Session:
    def __init__(self,folder):
        self.folder=folder
        self.inputs=dependencies()
        self.fb=readings()
        self.directory=folder/'t05-temp'
        self.directory.mkdir(exist_ok=True)
        self.fits={}

    def path(self,q):
        return self.directory/(digest([self.inputs,self.fb,q])[:32]+'.json')

    def run(self,q,load_only=False):
        path=self.path(q)
        key=digest([self.inputs,self.fb,q])
        if path.is_file():
            row=read(path)
            assert row['key']==key and digest(row['request'])==digest(q)
            return row
        assert not load_only,path
        args=(self.folder,q['pf'],q['parts'],q['high'],q['low'],q['edge'],q['hz'],TRIALS[q['plan']])
        if args not in self.fits:self.fits[args]=make(*args)
        cold,adj,info,data=self.fits[args]
        hot,warm=drift(cold,adj,q['rise'])
        y=simulate(hot,warm,data,q['hz'],q['steps'])
        row=dict(key=key,request=q,calibration=info,after=rm.fixture_hash(hot),machine=platform.machine(),result=y)
        assert self.inputs==dependencies()
        tmp=path.with_suffix('.writing')
        tmp.write_text(json.dumps(row,separators=(',',':'),allow_nan=False)+'\n')
        tmp.replace(path)
        print('fitted_thermal.py',q['plan'],q['pf'],[sum(i) for i in q['parts']],q['high'],q['low'],q['edge'],
              q['hz'],q['rise'],q['steps'],y['peak_V'],y['margin_V'],y['winding_W'],flush=True)
        return row


def decode(line):
    kind,pf,a,b,high,low,k,hz,d,n=line.split(':')
    return request(kind,int(pf),map(float,a.split('+')),map(float,b.split('+')),float(high),float(low),
                    int(k),int(hz),float(d),int(n))


if __name__=='__main__':
    job=Session(Path(sys.argv[1]))
    for item in sys.argv[2:]:job.run(decode(item))
