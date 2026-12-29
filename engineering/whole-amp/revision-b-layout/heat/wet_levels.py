"""Check for an intermediate maximum of U12 dissipation with the final mute shunt closed."""
from math import pi,isclose
from pathlib import Path
import json
import sys
from unittest.mock import patch
from dataclasses import replace
import wet_jobs as fixture
from wet_jobs import w,Point,sha,E,read,deck_text


def plan(hz):
    # Hold the earlier high rail, low series resistor and low contact resistance.
    scale=1+w.RES['R610'][2]/w.RES['R611'][2]
    guess=2*15.75/pi*scale
    # Use the pure sine estimate to locate the search, then test both reactive corners.
    values=[.1,1.,4.,7.,9.,10.,11.,12.,13.,14.,15.,16.]
    for v in values:
        yield Point(hz=hz,n=180,contact=.1,excitation=v)
    for v in (10.,11.,12.,16.):
        yield Point(hz=hz,n=180,contact=.1,c=1.1e-6,excitation=v)
    assert 11<guess<12


def run(folder,hz):
    assert hz in w.FREQ
    w.inspect()
    hot=E/'loss-wet-mute.json'
    original=read(hot)
    header={p.name:sha(p) for p in fixture.FILES}
    assert all(original['inputs'][k]==v for k,v in header.items())
    bias,=[r for r in original['idle'] if r['point']['temp']==70 and r['point']['rail']==15.75]
    adjust=max(0.,2*15.75*.010-bias['package_W'])
    saved=folder/'buf-b1'
    saved.mkdir(exist_ok=True)
    failed={}
    def single(q):
        deck=deck_text(q)
        k=w.sha256((str(header)+str(q)+deck).encode()).hexdigest()
        path=saved/(k[:24]+'.json')
        if path.is_file():
            x=read(path)
            assert x['key']==k
        else:
            try:
                with patch.object(w,'cards',deck_text):
                    value=w.transient(q)
                x=dict(key=k,value=value)
            except ArithmeticError as e:
                x=dict(key=k,error=str(e),condition=w.asdict(q))
            path.write_text(json.dumps(x,allow_nan=False)+'\n')
        if 'error' in x:
            failed[k]=x
            return None
        a=x['value']
        assert a['point']==w.asdict(q) and a['deck']==w.sha256(deck.encode()).hexdigest()
        assert abs(a['package_W']+a['load_output_W']-a['rail_input_W'])<1.e-7
        assert abs(a['capacitor_net_W'])<1.e-3 and a['delta_W']<.005
        assert isclose(a['R']['R616']['A']**2*q.r,a['R']['R616']['W'],abs_tol=1.e-10)
        a.update(static_adjust_W=adjust,U12_W=adjust+a['package_W'],
                 feeding_A=a['rail_rms_A']+adjust/(2*q.rail))
        print('wet_levels.py',hz,q.excitation,q.c,q.n,q.solver,a['U12_W'],a['R']['R616']['W'],flush=True)
        return a
    def test(q):
        for n in [q.n,q.n*2,q.n*4]:
            for solver in ('gear2','damped','gear1','first',*(fixture.ALTERNATIVES if n>=360 else ())):
                a=single(replace(q,n=n,solver=solver))
                if a is not None:return a
        raise ValueError(q)
    rows={q:test(q) for q in plan(hz)}
    at=max(rows,key=lambda q:rows[q]['U12_W'])
    high=max(rows,key=lambda q:rows[q]['R']['R616']['W'])
    # Refine the peak and both neighboring levels by sampling half-volt intervals.
    for dv in (-.5,.5):
        v=at.excitation+dv
        if 0<v<16:
            q=replace(at,excitation=v)
            rows[q]=test(q)
    at=max(rows,key=lambda q:rows[q]['U12_W'])
    refined={}
    for q in dict.fromkeys([at,high,*[k for k,r in rows.items() if r['point']['solver']!='gear2']]):
        a=rows[q]
        t=test(replace(q,n=2*a['point']['n']))
        delta=[abs(t['U12_W']-a['U12_W']),abs(t['R']['R616']['W']-a['R']['R616']['W'])]
        assert max(delta)<.005,(q,delta)
        refined[q]=dict(first=a,second=t,change_W=delta)
    check={q:refined[q]['second'] if q in refined else v for q,v in rows.items()}
    for metric in (lambda r:r['U12_W'],lambda r:r['R']['R616']['W']):
        peak=max(check,key=lambda q:metric(check[q]))
        if peak not in refined:
            a=rows[peak]
            t=test(replace(peak,n=2*a['point']['n']))
            change=[abs(t['U12_W']-a['U12_W']),abs(t['R']['R616']['W']-a['R']['R616']['W'])]
            assert max(change)<.005
            check[peak]=t
            refined[peak]=dict(first=a,second=t,change_W=change)
    assert header=={p.name:sha(p) for p in fixture.FILES}
    best=max(check.values(),key=lambda r:r['U12_W'])
    top=max(check.values(),key=lambda r:r['R']['R616']['W'])
    rec=dict(inputs={**header,Path(__file__).name:sha(Path(__file__)),hot.name:sha(hot),'wet_jobs.py':sha(Path(fixture.__file__))},
        hardware_verified=False,release=False,hz=hz,trial='WET_BUF peak superimposed on an interrupted wet signal. The 100 kΩ dry equivalent and supply rails are fixed.',
        estimate_peak_input_V=2*15.75/pi*1.1,idle=bias,values=list(check.values()),maximum=dict(U12=best,R616=top),
        refined=list(refined.values()),attempts=list(failed.values()))
    (E/f'wet-levels-{hz:g}.json').write_text(json.dumps(rec,allow_nan=False,indent=1)+'\n')
    print('peak at',hz,best['point']['excitation'],best['U12_W'],top['R']['R616']['W'],flush=True)


if __name__=='__main__':
    for arg in sys.argv[2:]:
        run(Path(sys.argv[1]),float(arg))
