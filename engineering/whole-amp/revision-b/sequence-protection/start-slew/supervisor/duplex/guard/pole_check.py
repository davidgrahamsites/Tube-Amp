"""Independent ngspice check of the reduced two-pole bound and the actual link load."""
import hashlib,sys
from math import pi
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[5]/'tools'))
import spice_runtime as sp

def simulate(r,dt_ns):
    # The analog poles are referred to the monitored rail. Run them concurrently.
    cards=["FB-509 reserve detector and broken pulse link",
        ".options reltol=1e-7 abstol=1e-11 vntol=1e-8 method=gear maxord=2",
        "Vdrive drv 0 3.366",
        "Vcut ok 0 PWL(0 1 1u 1 1.0001u 0)",
        "Slead drv link ok 0 LEAD",
        ".model LEAD SW(Ron=.1 Roff=1T Vt=.5 Vh=.001)",
        "Rpd link 0 10100","Cwire link 0 50p","Ipar 0 link 15u"]
    for k,q in r.items():
        cards+=[f"V{k} s{k} 0 PWL(0 {q['initial_V']} 1u {q['initial_V']} 1.0001u {q['loss_V']})",
                f"Rtap{k} s{k} t{k} 1k",f"Ctap{k} t{k} 0 {q['tau_us']}n",
                f"Ebuf{k} b{k} 0 t{k} 0 1",f"Rgain{k} b{k} out{k} 1k",
                f"Cgain{k} out{k} 0 {q['gain']/(2*pi)}n"]
    net='\n'.join(cards+['.end'])
    sp.load(net)
    try:
        sp.cmd('save v(link) '+' '.join(f'v(out{k})' for k in r))
        sp.cmd(f'tran {dt_ns}n 10u 0 {dt_ns}n')
        times=sp.vector('time')
        assert abs(times[-1]-1e-5)<1e-12
        def detect(k,level):
            v=sp.vector('v('+k+')')
            return next(t*1e6-1 for t,a in zip(times,v)if a<level)
        times_us={k:detect('out'+k,q['full_V'])for k,q in r.items()}
        assert max(abs(t-r[k]['step_us'])for k,t in times_us.items())<.0002+dt_ns*.001
        link=detect('link',.70)
        assert link<1.
        return dict(max_step_ns=dt_ns,samples=len(times),crossing_us=times_us,open_link_us=link,
                    net_sha256=hashlib.sha256(net.encode()).hexdigest())
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')

