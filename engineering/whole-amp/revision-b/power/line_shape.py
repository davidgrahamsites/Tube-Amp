"""Repeat the line challenge with an explicit time law for source voltage."""
import sys
import json
from pathlib import Path
import numpy as np
import pin_line as steps
from pin_line import E,sha,read,floor,corners,change,ENDS,RATE

def direct(folder,line,mode,phase):
    old,nodes,meta=steps.source_deck(folder,line,mode,phase)
    existing='Bscaled raw_ac 0 V=V(unscaled)*V(factor)'
    assert old.count(existing)==1
    at=meta['transition_s']
    restore=meta['restore_s']
    frac=1.-ENDS[line]/line
    ratio=f'1-{frac}*min(1,max(0,(time-{at})*1000))'
    if restore is not None:ratio+=f'+{frac}*min(1,max(0,(time-{restore})*1000))'
    voltage=f"Bscaled raw_ac 0 V=-{line*2**.5}*cos({2*np.pi*meta['frequency']}*time)*({ratio})"
    deck=old.replace(existing,voltage)
    assert deck.replace(voltage,existing)==old
    meta.update(indirect_fixture=meta['fixture'],fixture=steps.bias.fixture_hash(deck))
    meta['hashes'][Path(__file__).name]=sha(__file__)
    return deck,nodes,meta


def output(line,mode,phase):
    return E/f'pin-direct-{line}-{mode}-{phase}.json'


def run(folder,line,mode,phase):
    deck,nodes,meta=direct(folder,line,mode,phase)
    path=output(line,mode,phase)
    if path.exists():
        old=read(path)
        assert all(old[k]==v for k,v in meta.items())
        return old
    print('line_shape.py',line,mode,phase,flush=True)
    t,w=corners.solve(deck,tuple(dict.fromkeys(nodes)),35.e-6)
    ratio=1.-(1.-ENDS[line]/line)*np.clip(1000*(t-meta['transition_s']),0.,1.)
    if meta['restore_s'] is not None:
        ratio+=(1.-ENDS[line]/line)*np.clip(1000*(t-meta['restore_s']),0.,1.)
    pure=-line*2**.5*np.cos(2*np.pi*meta['frequency']*t)
    errors=dict(source_V=float(max(abs(w['line']-pure*ratio))),pilot_V=float(max(abs(w['unscaled']-pure))),
        envelope=float(max(abs(w['factor']-ratio))),product_V=float(max(abs(w['line']-w['unscaled']*w['factor']))))
    assert errors['envelope']<1.e-7 and max(errors.values())<.001,errors
    pre=floor.check(deck,t,w)
    assert pre['possible_with_cap_error'] and 35.<=pre['hold_cap']['min_V']<=35.007,pre
    scans=[steps.sample(t,w,i/(16*RATE)) for i in range(16)]
    result=dict(**meta,prior=pre,phases=scans,samples=len(t),errors=errors,
        max_change_with_error_V=max(q['max_increase_V'] for q in scans)+2*change.PER_READING,
        max_absolute_with_error_V=max(q['max_source_V'] for q in scans)+change.PER_READING,
        possible_calls=sum(s['earliest'] is not None for s in scans),
        certain_calls=sum(s['unavoidable'] is not None for s in scans))
    tmp=path.with_suffix('.pending')
    tmp.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    tmp.replace(path)
    return result


if __name__=='__main__':
    folder=Path(sys.argv[1])
    failures=[]
    for spec in sys.argv[2:]:
        a,b,c=spec.split(':')
        try:
            q=run(folder,int(a),b,c)
            print(spec,q['max_change_with_error_V'],q['possible_calls'],q['errors'],flush=True)
        except (AssertionError,ValueError):
            import traceback
            traceback.print_exc()
            failures.append(spec)
    if failures:raise SystemExit('Missing '+str(failures))
