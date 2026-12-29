"""Extract the working idle rails and stage voltages for AC checks at the same operating point."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np
from warm_net import m,hold,fixture_hash
from playing import net,rated
from check_output_bias_loss import IncompleteTransient

EXTRA=('mix_out','wet_ac','fx_return','in_ac','send_in','cl_p1','tone_feed','cl_in','cl_k1','pi_p1','pi_p2','pi_k','pi_g1','pi_g2','pi_tail_top','nfb_node','screen_mon','hold_cap')
RAILS=('b_main','b_pre','screen_limited','bias_grid')


def read_deck(folder,line,step):
    d=net(folder,line)
    assert 'Bsource PICKUP 0 V=0.0*' in d
    route=folder/f'idle-{line}.json'
    sig=sha256((fixture_hash(d)+sha256(Path(__file__).read_bytes()).hexdigest()+str(step)).encode()).hexdigest()
    if route.exists() and (record:=json.loads(route.read_text()))['key']==sig:return record
    names=tuple(dict.fromkeys(hold.SENSE+EXTRA))
    assert all(n.lower() in d.lower() for n in names)
    print('idle',line,step,flush=True)
    incomplete=[]
    for resolution in (step,step/2,step/4):
        try:
            t,w=hold.traces(d,1.20,resolution,names)
            hold.SP.cmd('remcirc')
            break
        except IncompleteTransient as e:
            incomplete.append(str(e))
            hold.SP.cmd('remcirc')
    else:
        raise AssertionError(incomplete)
    assert t[-1]>=1.2-1e-8 and np.all(np.diff(t)>0)
    rp=float(rated.one_line(d,'RPA ').split()[-1])
    lines=[]
    for z in range(7,13):
        sample=np.arange(5000)*.00002+(z-1)/10
        s={n:np.interp(sample,t,v) for n,v in w.items()}
        assert all(np.isfinite(v).all() for v in s.values())
        for a in 'ab':
            s['plate_'+a+'_A']=(s['p'+a+'_w']-s['ot_p'+a])/rp
            s['screen_'+a+'_A']=(s['screen_limited']-s['el34_s'+a])/1874.
            s['plate_'+a+'_W']=s['plate_'+a+'_A']*(s['ot_p'+a]-s['k_'+a])
        lines.append(dict(end_s=z/10,mean={n:float(v.mean()) for n,v in s.items()},
                         extrema={n:[float(min(v)),float(max(v))] for n,v in s.items()}))
    drift={n:lines[-1]['mean'][n]-lines[-2]['mean'][n] for n in lines[-1]['mean']}
    rails={n:lines[-1]['mean'][n] for n in RAILS}
    result=dict(key=sig,line_V=line,source=fixture_hash(d),rp_ohm=rp,step_s=resolution,samples=len(t),
        incomplete=incomplete,history=lines,drift=drift,rails=rails)
    print(line,rails,{n:round(drift[n],6) for n in RAILS},flush=True)
    route.write_text(json.dumps(result,allow_nan=False)+'\n')
    return result


if __name__=='__main__':
    folder=Path(sys.argv[1])
    rows=[read_deck(folder,l,35e-6) for l in (108,235.4,198,242,132,120,220)]
    (m.OUT/'idle.json').write_text(json.dumps(dict(hardware_verified=False,method='Use the last 100 ms of a 1.20 s warm idle simulation at zero input. Keep six consecutive 100 ms means and the last change. No cold startup or bias adjustment.',cases=rows),indent=1,allow_nan=False)+'\n')
