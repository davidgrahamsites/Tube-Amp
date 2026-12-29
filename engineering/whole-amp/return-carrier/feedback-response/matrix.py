"""Evaluate each rail separately on H copper. Native K parity is checked by bind.py."""
import sys
from itertools import product
import fixture as f
from fixture import h,p,np,ti,sp

CHOSEN=(10,267,2.2)
CORNERS=list(product((.999,1.001),(.999,1.001),(.95,1.05)))


def edge(d,lib,signal,sign,ns,keep=False):
    """Mirror the original +10 mV fixture and capture all three signed outputs."""
    assert sign in (-1,1) and signal in ('bias','A','B')
    if signal=='bias':
        feed='R17 MID_RAW BIAS5 10000'
        assert d.count(feed)==1
        tmp=[v.replace(feed,'R17 feed BIAS5 10000') for v in d]
        tmp.append('Vfeed feed MID_RAW PWL(0 0 1u 0 1.02u 10m)')
        net,_=p.circuit(tmp,lib,stimulus='bias')
        out='eqmid'
    else:
        net,out=p.circuit(d,lib,signal,'step')
    marker='VA 0 EQMID TLV9152'
    assert net.count(marker)==net.count('1.02u 10m)')==1
    net=net.replace(marker,'VA 0 pin7 TLV9152\nVmeter pin7 EQMID 0')
    if sign<0:
        net=net.replace('1.02u 10m)','1.02u -10m)')
    ti.load(net)
    sp.cmd('save i(vmeter) '+' '.join(f'v({n})' for n in ti.NODES))
    sp.cmd(f'tran {ns}n 161u 0 {ns}n')
    t=np.asarray(sp.vector('time'))
    assert t[0]==0 and abs(t[-1]-.000161)<1e-12
    vals={k:np.asarray(sp.vector(f'v({k})')) for k in ti.NODES}
    ti.verify_dc({k:v[0] for k,v in vals.items()})
    i=np.asarray(sp.vector('i(vmeter)'))*1e6
    ti.clear()
    v=sign*vals[out]
    test=h.analysis.step(t,v)
    assert np.isfinite(i).all()
    test.update(sign=sign,max_step_ns=ns,pin7_idle_uA=float(i[0]),pin7_peak_uA=float(max(abs(i))),
        pin7_min_uA=float(min(i)),pin7_abs_change_uA=float(max(abs(i-i[0]))),
        pin5_change_mV=float(max(sign*(vals['bias5']-vals['bias5'][0]))*1e3))
    if keep:
        us=np.arange(0,6.001,.01)
        test['trace_mV']=np.interp(us,t*1e6-1,(v-v[0])*1e3).tolist()
    return test


def row(parts,area,state,lib,scales,zref):
    d=f.deck(parts,area,state,CHOSEN,scales)
    nominal=scales==(1,1,1)
    # Adaptive interpolation. Repeat limiting corners with tighter steps separately.
    step_ns=40 if nominal else 160
    freq,gain,bias=p.transfer(d,lib)
    return dict(**p.key(state),scales=scales,bias=bias,audio_vs_H=p.compare(freq,gain,zref),
        loops={u:p.sweep(d,lib,u) for u in 'AB'},
        steps={u:[edge(d,lib,u,s,step_ns) for s in [1,-1]] for u in ('B','bias','A')})


def run(parts,area,lib):
    collected=[]
    for state in p.STATES[rail*4:rail*4+4]:
        hdeck=f.deck(parts,area,state,f.H)
        _,zref,_=p.transfer(hdeck,lib)
        for scales in [(1,1,1)]+CORNERS:
            r=row(parts,area,state,lib,scales,zref)
            collected.append(r)
            print(rail,len(collected),state[2:],scales,
                  *(round(max(v['peak_mV'] for v in r['steps'][u]),4) for u in ('B','bias')),flush=True)
    return dict(files=f.source_files('matrix.py'),copper='T05-H',
                values=['R219 10 ohm','R220 267 ohm','C148 2.2 nF'],rows=collected)


if __name__=='__main__':
    assert len(sys.argv)>2 and sys.argv[1] in ('low','high')
    tag=sys.argv.pop(1)
    rail=int(tag=='high')
    print('feedback-response matrix.py',tag,flush=True)
    f.script(run,tag)

