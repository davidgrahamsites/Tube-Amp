"""Challenge the extra bias detector with a quiet line transition on the same primary setting."""
from pathlib import Path
import json
import sys
import re
import numpy as np
import pin_change as change
from pin_change import E,read,sha,matrix,bias,corners,floor,RATE,LOOKBACK

ENDS={132:108,242:198}
TESTS=('132:two:peak 242:two:peak 132:two:zero 242:two:zero 132:one:peak 242:one:peak '
       '132:two:return 242:two:return').split()


def source_deck(folder,line,mode,phase):
    # Apply a line envelope without changing the primary connection, secondary parameters or load.
    assert f'{line}:{mode}:{phase}' in TESTS
    raw,ref,_,_,nodes,_=matrix.base(folder,line,'tap',mode)
    parent=matrix.stored(line,'tap','two')
    seed=read(parent)['attempts'][-1]['seed_V']
    x,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={seed:.12f}',raw)
    assert n==1
    origin=next(r for r in x.splitlines() if r.startswith('Vline '))
    hz=60 if line<150 else 50
    peak=line*2**.5
    assert origin==f'Vline line 0 DC {-peak} SIN(0 {peak} {hz} 0 0 -90)'
    at=.8+(.25/hz if phase=='zero' else 0.)
    duration=.001
    down=ENDS[line]/line
    restore=1.3 if phase=='return' else None
    shape=f'0 1 {at} 1 {at+duration} {down}'
    if restore is not None:shape+=f' {restore} {down} {restore+duration} 1'
    # Keep Vline as the series ammeter. Move the sine to an unloaded pilot.
    # The source resistance, transformer and all return nodes stay unchanged.
    new=origin.replace('Vline line ','Vpilot unscaled ')+f'\nVscale factor 0 PWL({shape})\nBscaled raw_ac 0 V=V(unscaled)*V(factor)\nVline raw_ac line 0'
    d=x.replace(origin,new)
    assert d.replace(new,origin)==x and 'Bfault ' not in d and 'Bprimary ' not in d
    info=dict(hardware_verified=False,release=False,from_V=line,low_V=ENDS[line],frequency=hz,mode=mode,phase=phase,
              transition_s=at,rise_s=duration,restore_s=restore,step_us=35.,dose_uA=[*change.p.PAIRS[mode],16 if mode=='two' else 0],
              source=bias.fixture_hash(x),fixture=bias.fixture_hash(d),
              hashes={p.name:sha(p) for p in [Path(__file__),Path(change.__file__),Path(matrix.__file__),parent]},
              scope='One quiet primary connection, 1 ms amplitude ramp, low reserve seed and fixed winding model. Observe only. No fault, primary opening, drive, threshold update or live control.')
    # The open-fault injector creates tap_feed. A healthy line has no such node.
    assert 'tap_feed' not in d and nodes.count('tap_feed')==1
    monitored=tuple(n for n in nodes if n!='tap_feed')
    return d,monitored+('line','unscaled','factor'),info


def sample(t,w,offset):
    x=np.arange(int((t[-1]-offset)*RATE)+1)/RATE+offset
    assert len(x)>=7000
    y=np.interp(x,t,w['bias_out'])
    n=np.arange(change.START,len(x))
    rise=y[n]-y[n-LOOKBACK]
    high=y[n]
    k=int(np.argmax(rise))
    def hit(err):
        j=np.flatnonzero((rise+2*err>=change.CHANGE)|(high+err>=change.ABSOLUTE))
        return float(x[n[j[0]]]+1./RATE) if j.size else None
    return dict(offset_s=offset,max_source_V=float(max(high)),max_increase_V=float(rise[k]),peak_s=float(x[n[k]]),
        min_source_V=float(min(high)),prior_V=float(y[n[k]-LOOKBACK]),peak_source_V=float(high[k]),
        earliest=hit(change.PER_READING),unavoidable=hit(-change.PER_READING))


def output(line,mode,phase):
    return E/f'pin-line-{line}-{mode}-{phase}.json'


def solve(folder,line,mode,phase,preview=False):
    d,nodes,info=source_deck(folder,line,mode,phase)
    if preview:return info['fixture']
    target=output(line,mode,phase)
    if target.exists():
        q=read(target)
        assert all(q[k]==v for k,v in info.items())
        return q
    print('pin_line.py',line,mode,phase,flush=True)
    t,w=corners.solve(d,tuple(dict.fromkeys(nodes)),35e-6)
    assert np.max(abs(w['line']-w['unscaled']*w['factor']))<.001
    assert max(abs(w['unscaled']+line*2**.5*np.cos(2*np.pi*info['frequency']*t)))<.001
    at=info['transition_s']
    restore=info['restore_s']
    right=restore if restore is not None else t[-1]
    assert max(abs(w['factor'][t<at] - 1))<1.e-7
    assert max(abs(w['factor'][(t>at+.001)&(t<right)] - ENDS[line]/line))<1.e-7
    if restore is not None:assert max(abs(w['factor'][t>restore+.001]-1))<1.e-7
    pre=floor.check(d,t,w)
    assert pre['possible_with_cap_error'] and 35.<=pre['hold_cap']['min_V']<=35.007
    phases=[sample(t,w,i/(16*RATE)) for i in range(16)]
    q=dict(**info,prior=pre,phases=phases,samples=len(t),
           max_change_with_error_V=max(z['max_increase_V'] for z in phases)+2*change.PER_READING,
           max_absolute_with_error_V=max(z['max_source_V'] for z in phases)+change.PER_READING,
           possible_calls=sum(v['earliest'] is not None for v in phases),
           certain_calls=sum(v['unavoidable'] is not None for v in phases))
    tmp=target.with_suffix('.pending')
    tmp.write_text(json.dumps(q,indent=1,allow_nan=False)+'\n')
    tmp.replace(target)
    return q


if __name__=='__main__':
    folder=Path(sys.argv[1])
    failures=[]
    for spec in (TESTS if sys.argv[2]=='--preview' else sys.argv[2:]):
        level,allocation,phase=spec.split(':')
        try:
            x=solve(folder,int(level),allocation,phase,sys.argv[2]=='--preview')
            print(spec,x if isinstance(x,str) else (x['max_change_with_error_V'],x['possible_calls']),flush=True)
        except (AssertionError,ValueError):
            import traceback
            traceback.print_exc()
            failures.append(spec)
    if failures:raise SystemExit('Incomplete '+str(failures))
