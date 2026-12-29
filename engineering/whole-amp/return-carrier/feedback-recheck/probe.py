"""Connect the H circuit explicitly, then reuse the accepted TI runtime and two-port probes."""
import argparse
import json
import sys
from pathlib import Path
from itertools import product
import numpy as np
import layout as h

_paths=sys.path[:]
try:
    sys.path.insert(0,str(h.BASE))
    import solver as ti
    from run_review import normalize, RAILS
finally:
    sys.path[:]=_paths
assert Path(ti.__file__).resolve()==h.BASE/'solver.py'
sp=ti.sp
STATES=tuple((va,vp,heavy,source) for (va,vp),heavy,source in product(RAILS,(False,True),(100,1000000)))


def key(state):
    return dict(zip(('VA_V','VP_V','heavy','source_ohm'),state))


def circuit(deck,lib,unit=None,stimulus='loop'):
    """Build from the sealed U1 mapping. Split only the requested amplifier output."""
    lines=deck[:]
    assert all(sum(line.startswith(name+' ') for line in lines)==1 for name in h.NEW)
    for which,plus,minus,output in [('A','LP_IN','EQ_OUT','EQ_OUT'),('B','BIAS5','FB','EQMID')]:
        pin=output
        if unit==which:
            receiver=output.lower()
            if stimulus=='step':
                lines.append(f'Voffset {minus} inv PWL(0 0 1u 0 1.02u 10m)')
                minus='inv'
            elif stimulus=='loop':
                pin='pin'
        lines.append(f'X{which} {plus} {minus} VA 0 {pin} TLV9152')
    if stimulus=='audio':
        lines=[s.replace('Rsource FX_LV_GAIN_OUT 0 ','Rsource FX_LV_GAIN_OUT drive ') for s in lines]
        lines.append('Vtest drive 0 DC 0 AC 1')
    return '\n'.join(lines+lib+['.end'])+'\n',receiver if unit else None


def sweep(deck,lib,unit,points=100):
    net,out=circuit(deck,lib,unit)
    drives=ti.lp.injections(net,out,'pin')
    f,v,bias=ti.ac(drives['voltage'],out,points)
    fi,i,other=ti.ac(drives['current'],out,points)
    assert np.array_equal(f,fi) and len(f)==7*points+1 and np.allclose(f[[0,-1]],[10,1e8])
    assert max(abs(bias[k]-other[k]) for k in bias)<1e-7
    return h.analysis.metrics(f,ti.lp.return_ratio(v,i,out))


def pulse(deck,lib,unit,ns=40):
    net,out=circuit(deck,lib,unit,'step')
    ti.load(net)
    sp.cmd('save '+' '.join(f'v({k})' for k in ti.NODES))
    sp.cmd(f'tran {ns}n 161u 0 {ns}n')
    t=np.array(sp.vector('time'))
    assert t[0]==0 and abs(t[-1]-.000161)<1e-12
    ti.verify_dc({n:float(sp.vector(f'v({n})')[0]) for n in ti.NODES})
    v=np.array(sp.vector(f'v({out})'))
    ti.clear()
    return h.analysis.step(t,v)


def transfer(deck,lib):
    net,_=circuit(deck,lib,stimulus='audio')
    ti.load(net)
    sp.cmd('op')
    bias={n:float(sp.vector(f'v({n})')[-1]) for n in ti.NODES+['fb','comp','mid_raw']}
    ti.verify_dc(bias)
    assert abs(bias['fb']-bias['eqmid'])<1e-6 and abs(bias['comp']-bias['fb'])<1e-6
    bias['VA_A']=-sp.vector('i(vva)')[-1]
    bias['VP_A']=-sp.vector('i(vvp)')[-1]
    sp.cmd('ac dec 100 20 20k')
    f=np.real(sp.vector('frequency'))
    gain=np.subtract(sp.vector('v(linp)'),sp.vector('v(linn)'))
    assert len(f)==301 and np.allclose(f[[0,-1]],[20,20000]) and np.min(abs(gain))>1e-5
    ti.clear()
    return f,gain,bias


def compare(f,z,ref):
    dB=20*np.log10(abs(z/ref))
    deg=np.angle(z/ref,deg=True)
    return dict(points=len(f),peak_abs_dB=float(max(abs(dB))),at_Hz=float(f[np.argmax(abs(dB))]),
                peak_abs_deg=float(max(abs(deg))),at_deg_Hz=float(f[np.argmax(abs(deg))]),
                delta_dB_20Hz_200Hz_2kHz_20kHz=dB[::100].tolist())


def script(func,filename):
    if not __debug__:
        raise RuntimeError('Turn on assertions')
    ap=argparse.ArgumentParser()
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument('--save',action='store_true')
    mode.add_argument('--check',action='store_true')
    ap.add_argument('--model',type=Path)
    args=ap.parse_args()
    parts,area,old=h.evidence()
    lib,sha=ti.model(args.model)
    assert old['TI']['sha256']==sha
    result=normalize(dict(board='T05-H',hold=True,release=False,hardware_verified=False,TI=old['TI'],
        **func(parts,area,old,lib)))
    path=h.HERE/'evidence'/filename
    if args.save:
        path.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    else:
        assert h.read(path)==result,'Simulation differs from the retained result'
    print('Verified',filename,flush=True)

