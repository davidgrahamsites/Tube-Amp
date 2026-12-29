"""Run and refine selected wet-buffer corners. Keep all aborted solver attempts visible."""
from pathlib import Path
from itertools import product
import sys
import json
from unittest.mock import patch
import wet_stress as w
from wet_stress import Point,sha,E,replace,read

NORMAL=w.cards
ALTERNATIVES={
 'prior_2':'maxord=2 reltol=.01 vntol=1.e-4 abstol=1.e-9 chgtol=1.e-13',
 'prior_1':'maxord=1 reltol=.01 abstol=1.e-8 gmin=1.e-9',
 'damped_2':'maxord=2 reltol=.02 abstol=1.e-8 gmin=1.e-8 vntol=1.e-4',
 'damped_1':'maxord=1 reltol=.015 abstol=1.e-8 gmin=1.e-8'}


def deck_text(q):
    if q.solver not in ALTERNATIVES:return NORMAL(q)
    base=NORMAL(replace(q,solver='gear2'))
    prefix=base.split('.options temp=')[0]
    new=base.replace('method=gear maxord=2 itl4=600','method=gear '+ALTERNATIVES[q.solver]+' itl4=600')
    assert new!=base and new.split('.options temp=')[0]==prefix
    return new


FILES=[Path(w.__file__),w.LIB,E/'b1-positions.csv',E/'reverb-geometry.json',w.W/'simulation/wet-resistor-buffer.json']


def cases():
    # All R/C corners at the larger rails. Also test supply floor, contact resistance and nominal build.
    for f in (1000.,20000.,82.4):
        for r,c in product([w.LOW,w.HIGH],[9.e-7,1.1e-6]):
            yield Point(hz=f,r=r,c=c)
        for v,t,j in ((14.25,70.,1.),(15.75,25.,1.),(15.75,70.,.1)):
            yield Point(hz=f,rail=v,temp=t,contact=j)
        yield Point(hz=f,r=560.,c=1.e-6,rail=15.,temp=25.,contact=.1)


def run(folder):
    mpn=w.inspect()
    path=folder/'buf-b1'
    path.mkdir(exist_ok=True)
    header={p.name:sha(p) for p in FILES}
    failures={}
    trials={}
    def sample(q):
        deck=deck_text(q)
        key=w.sha256((str(header)+str(q)+deck).encode()).hexdigest()
        f=path/(key[:24]+'.json')
        if f.is_file():
            z=read(f)
            assert z['key']==key
        else:
            try:
                with patch.object(w,'cards',deck_text):
                    value=w.transient(q)
                assert value['deck']==w.sha256(deck.encode()).hexdigest()
                z=dict(key=key,value=value)
            except ArithmeticError as err:
                z=dict(key=key,error=str(err),condition=w.asdict(q))
            f.write_text(json.dumps(z,allow_nan=False)+'\n')
        if 'error' in z:
            failures[key]=z
            return None
        a=z['value']
        assert abs(a['rail_input_W']-a['package_W']-a['load_output_W'])<1.e-7
        assert w.asdict(q)==a['point']
        return a

    def settle(q,n):
        for solver in ('gear2','damped','gear1','first',*(ALTERNATIVES if n>=360 else ())):
            r=sample(replace(q,n=n,solver=solver))
            if r is not None:return r
        return None

    def test(q,n):
        x=settle(q,n)
        if not x:return None
        idle=Point(hz=1000.,rail=q.rail,temp=q.temp,excitation=0.)
        key=str((q.rail,q.temp))
        if key not in trials:trials[key]=settle(idle,180)
        bias=trials[key]
        assert bias is not None
        # Carry over the 5 mA maximum quiescent current screen for each section.
        x['static_adjust_W']=max(0.,2*q.rail*.010-bias['package_W'])
        x['U12_W']=x['package_W']+x['static_adjust_W']
        x['feeding_A']=x['rail_rms_A']+x['static_adjust_W']/(2*q.rail)
        return x

    checked={}
    for i,q in enumerate(sorted(cases(),key=lambda x:(x.hz==20000.,x.hz==82.4))):
        x=test(q,180) or test(q,360) or test(q,720)
        if x is None:raise ArithmeticError(q)
        print('wet_jobs.py',i,q.hz,q.r,x['point']['solver'],x['U12_W'],x['R']['R616']['W'],x['delta_W'],len(failures),flush=True)
        checked[q]=x
    a=max(checked,key=lambda k:checked[k]['U12_W'])
    b=max(checked,key=lambda k:checked[k]['R']['R616']['W'])
    refined={}
    refine=[a,b,*[q for q,x in checked.items() if x['point']['solver']!='gear2']]
    for q in dict.fromkeys(refine):
        x=checked[q]
        n=2*x['point']['n']
        y=test(q,n) or test(q,2*n)
        assert y is not None,q
        diff=[abs(y['U12_W']-x['U12_W']),abs(y['R']['R616']['W']-x['R']['R616']['W'])]
        assert max(diff)<.01,(q,diff)
        print('refine',q,diff,flush=True)
        refined[q]=dict(original=x,finer=y,delta_W=diff)
    assert len(checked)==24
    worst={'junction':refined[a]['finer'],'resistor':refined[b]['finer']}
    rows=list(checked.values())+[r['finer'] for r in refined.values()]
    assert max(v['delta_W'] for v in rows)<.005
    assert max(v['R']['R616']['delta_W'] for v in rows)<.005
    assert max(abs(v['capacitor_net_W']) for v in rows)<.001
    assert header=={p.name:sha(p) for p in FILES}
    rec=dict(inputs={**header,Path(__file__).name:sha(Path(__file__))},part=mpn,R616_screen_ohm=[w.LOW,w.HIGH],
        transient=list(checked.values()),idle=list(trials.values()),refined=list(refined.values()),selected=worst,
        solver_retries=ALTERNATIVES,attempts=list(failures.values()),hardware_verified=False,release=False,
        assumption='Forced 16 V peak WET_BUF. Upstream K3 open and output shunt closed. Old fixture load of 100 kΩ replaces the dry path. No mechanical switching, thermal feedback or acoustic simulation.')
    (E/'loss-wet-mute.json').write_text(json.dumps(rec,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
