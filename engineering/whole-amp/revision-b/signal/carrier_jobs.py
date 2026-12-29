"""Replay selected return trials. Keep terminal powers, conductor losses and stored energy separate."""
from pathlib import Path
import sys
import json
from platform import machine
import bin_snapshot as snap
from bin_snapshot import rm,sha,E,read,digest
import bridge_draw as meter
import carrier_meter as cm

HERE=Path(__file__).resolve().parent
VARIANTS={'reference':cm.CHOKE,'typical':.0604,'warm':cm.CHOKE*(1+cm.K*60)}


def params():
    files=[Path(__file__),*[Path(m.__file__)for m in (cm,snap,meter,rm,snap.b)]]
    return {p.name:sha(p)for p in files}


def simulate(folder,row,kind):
    _,_,d=snap.deck(folder,row)
    q=row['request']
    r=row['result']
    if kind!='reference':
        for side in ('p','n'):d=rm.replace(d,'Rbridge'+side,cm.SWITCH+VARIANTS[kind])
    v=q['hz']
    n=q['steps']
    t,w=meter.capture(d,v,n)
    levels=rm.trial.levels(t,w['fx_return'],v)
    a=levels['fundamental_Vpk']
    cyc=[cm.cycle(t,w,v,d,k,q['pf'])for k in (17,18)]
    for y in cyc:
        assert y['intervals']>=n-1
        assert y['limits_V'][0]>0. and y['limits_V'][1]<15.
        assert abs(y['error_W'])<1.e-5,y['error_W']
    comp={}
    if kind=='reference':
        end=cyc[-1]
        comp=dict(peak_V=abs(a-r['peak_V']),rms_leg_A=abs(end['rms_A']['positive']-r['primary_leg_A']),
             copper_W=abs(end['losses_W']['low']+end['losses_W']['high']-r['winding_W']))
        assert comp['peak_V']<2.e-5 and comp['rms_leg_A']<2.e-5 and comp['copper_W']<2.e-5,comp
    return dict(variant=kind,deck=rm.fixture_hash(d),key=row['key'],case=snap.identity(row),machine=machine(),
                hz=v,steps=n,peak_V=a,margin_V=min(a-r['limits_V'][0],r['limits_V'][1]-a),
                choke_ohm_each=VARIANTS[kind],cycles=cyc,profile_difference=comp)


class Cache:
    def __init__(self,root):
        self.root=root
        self.path=root/'t05-bridge'
        self.path.mkdir(exist_ok=True)
        self.inputs=params()
    def query(self,row,kind,read_only=False):
        index=digest([row['key'],kind,self.inputs])
        f=self.path/(index[:28]+'.json')
        if not f.exists():
            assert not read_only,(snap.identity(row),kind)
            rec=simulate(self.root,row,kind)
            assert self.inputs==params()
            tmp=f.with_suffix('.new')
            tmp.write_text(json.dumps(dict(index=index,inputs=self.inputs,record=rec),allow_nan=False)+'\n')
            tmp.replace(f)
            print('carrier_jobs.py',rec['case'],kind,rec['margin_V'],max(q['output_W']for q in rec['cycles']),
                  max(abs(q['error_W'])for q in rec['cycles']),flush=True)
        data=read(f)
        assert data['index']==index and self.inputs==data['inputs']
        rec=data['record']
        assert rec['case']==snap.identity(row) and rec['variant']==kind and rec['key']==row['key']
        return rec


def run(folder,args):
    job=Cache(folder)
    for arg in args:
        name,kind,*which=arg.split(':')
        for row in snap.jobs(folder,[name]):
            if which and snap.identity(row) not in which:continue
            job.query(row,kind)


if __name__=='__main__':run(Path(sys.argv[1]),sys.argv[2:])
