"""Run two-port loop probes and direct closed-loop tests with the TI Rev. B library."""
from hashlib import sha256
from io import BytesIO
import sys
from urllib.request import urlopen
from zipfile import ZipFile
import numpy as np
from board import WHOLE, read

PROBE = WHOLE / 'effects-loop/tools'
paths = sys.path[:]
try:
    sys.path.insert(0,str(PROBE))
    import loop_probe as lp
finally:
    sys.path[:] = paths
sp = lp.sp
sp.cmd('set ngbehavior=psa')
URL = 'https://www.ti.com/lit/zip/SBOMB53'
NODES = ['eq_out','eqmid','lp_in','bias5','sum_lp','linp','linn','vp','va']


def model(path=None):
    if path is None:
        with urlopen(URL,timeout=30) as request:
            raw = ZipFile(BytesIO(request.read())).read('tlv9152.lib')
    else:
        raw = path.read_bytes()
    expected = read(WHOLE/'revision-b/return-ripple/evidence/load.json')['models']['TLV9152']
    assert sha256(raw).hexdigest() == expected
    lines = raw.decode('latin1').splitlines()
    assert '.subckt TLV9152 IN+ IN- VCC VEE OUT' in lines
    return [line for line in lines if line.strip() and not line.lstrip().startswith('*')], expected



def circuit(deck, lib, which, step=False, alternate=False):
    """Probe both paths at the output or repeat at the inverting input."""
    output = 'eq_out' if which=='A' else 'eqmid'
    body = list(deck)
    feedback = 'fb' if 'Rfb EQMID FB 499' in deck else 'eqmid'
    receiver,source = output,'pin'
    for unit,plus,node,neg in [('A','lp_in','eq_out','eq_out'),('B','bias5','eqmid',feedback)]:
        pin = node
        if unit == which:
            if step:
                body.append(f'Voffset {neg} inv PWL(0 0 1u 0 1.02u 10m)')
                neg = 'inv'
            elif alternate:
                receiver,source = 'inv',neg
                neg = 'inv'
            else:
                pin = 'pin'
        body.append(f'X{unit} {plus} {neg} VA 0 {pin} TLV9152')
    return '\n'.join(body+lib+['.end'])+'\n',receiver,source


def load(net):
    sp.logs.clear()
    sp.load(net)
    sp.cmd('optran 1 0 0 0 0 0')


def clear():
    problems = [s for s in sp.logs if any(x in s.lower() for x in
                ('warning', 'error', 'aborted','failed','singular','stepping'))]
    sp.cmd('destroy all')
    sp.cmd('remcirc')
    assert not problems, problems[:3]


def verify_dc(bias):
    assert abs(bias['eqmid']-bias['vp']/2)<.001
    assert abs(bias['eq_out']-bias['eqmid'])<.012
    assert abs(bias['bias5']-bias['eqmid'])<.001
    assert abs(bias['lp_in']-bias['eq_out'])<.001
    assert max(abs(bias[n]-3) for n in ('linp','linn'))<.01


def ac(net,receiver,points):
    load(net)
    sp.cmd('op')
    bias = {k:float(sp.vector(f'v({k})')[-1]) for k in NODES}
    verify_dc(bias)
    sp.cmd(f'ac dec {points} 10 100Meg')
    f = np.real(sp.vector('frequency'))
    vectors = {receiver: np.array(sp.vector(f'v({receiver})')),
               'vprobe':np.array(sp.vector('i(vprobe)'))}
    clear()
    return f,vectors,bias


def sweep(deck,lib,which,ppd=100,alternate=False):
    net,receiver,source = circuit(deck,lib,which,alternate=alternate)
    circuits = lp.injections(net,receiver,source)
    f,v,bias=ac(circuits['voltage'],receiver,ppd)
    fi,i,second=ac(circuits['current'],receiver,ppd)
    assert np.array_equal(f,fi) and np.allclose(f[[0,-1]],[10,1.e8])
    ratio = lp.return_ratio(v,i,receiver)
    assert np.isfinite(ratio).all()
    shift=max(abs(bias[k]-second[k]) for k in bias)
    assert shift<1.e-7
    return f,ratio,bias,shift


def transient(deck,lib,which,step_ns=40):
    net,out,_=circuit(deck,lib,which,True)
    load(net)
    sp.cmd('save '+' '.join(f'v({k})' for k in NODES))
    sp.cmd(f'tran {step_ns}n 161u 0 {step_ns}n')
    t=np.array(sp.vector('time'))
    assert abs(t[-1]-161e-6)<1e-12 and t[0]==0
    signals={k:np.array(sp.vector(f'v({k})')) for k in NODES}
    verify_dc({k:v[0] for k,v in signals.items()})
    clear()
    return t,signals,out


def audio(deck,lib):
    d=[s.replace('Rsource FX_LV_GAIN_OUT 0 ', 'Rsource FX_LV_GAIN_OUT drive ') for s in deck]
    net,_,_=circuit(d+['Vtest drive 0 DC 0 AC 1'],lib,'A',step=True)
    load(net)
    sp.cmd('op')
    verify_dc({k:float(sp.vector(f'v({k})')[-1]) for k in NODES})
    sp.cmd('ac dec 100 20 20k')
    f=np.real(sp.vector('frequency'))
    gain=np.subtract(sp.vector('v(linp)'),sp.vector('v(linn)'))
    assert np.allclose(f[[0,-1]],[20,20000]) and np.min(abs(gain))>1e-5
    clear()
    return f,gain

