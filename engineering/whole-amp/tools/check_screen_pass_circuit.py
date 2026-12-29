"""Evaluate a source follower and a low-voltage reference behind a high-voltage cascode."""
import argparse
import hashlib
from itertools import product
import json
from pathlib import Path
import re

import numpy as np
import spice_runtime as sp

RESULT = sp.OUT/'screen-pass-circuit.json'
MODEL_SHA = '96e446ced7019ef3613c5214b94194071be26b06cdcd8549c3184c82a30b1c25'


def reference_model(path, checksum=MODEL_SHA):
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == checksum
    s = raw.decode('utf-8').replace('\r\n','\n').replace(' PARAMS:', '').replace('TC=0,0','')
    s = re.sub(r'0Vdc','0',s,flags=re.I)
    s = re.sub(r'\bif\(', 'ternary_fcn(', s,flags=re.I)
    s = s.replace('LIMIT(', 'clipval(')
    return '.func clipval(x,a,b) {max(min(a,b),min(x,max(a,b)))}\n' + s


def deck(model, supply, load, vt=3.5, beta=30, fault='none', comp='2.2n'):
    # Model pin names, not interchangeable package pin numbers.
    # The MOS and NPN models below are sensitivities, not vendor models.
    extra = {'pass_short':'Rshort raw out .01', 'sense_top_open':'',
             'sense_bottom_open':'', 'shunt_open':'', 'none':''}[fault]
    rf = '1T' if fault=='sense_top_open' else '499k'
    rb = '1T' if fault=='sense_bottom_open' else '10.0499k'
    rs = '1T' if fault=='shunt_open' else '165k'
    return f"""screen pass test, independent stiff raw rail
.options reltol=1e-5 abstol=1e-11 vntol=1e-7 itl1=300
.nodeset v(out)=375 v(fb)=2.5 v(gp)=379 v(cath)=6 v(base)=6.65
Vraw raw 0 {supply}
Mpass raw gp src src pass L=1u W=1u
.model pass NMOS(level=1 Vto={vt} Kp=1 lambda=.001)
Rsource src out .15
Cg1 gp src 10.57n
Cg2 gp raw 130p
Cds raw src 470p
Rpull1 raw pull 75k
Rpull2 pull gate 75k
Rstop gate gp 1k
Dgs src gp z12
.model z12 D(Is=1n Rs=1 Bv=12 Ibv=1m)
Rcol1 gate jcol {rs}
Rcol2 jcol col 165k
Qcas col base cath cas
.model cas NPN(Bf={beta} Vaf=80 Is=1e-13 Cjc=10p Cje=60p)
Rbase1 raw b1 82k
Rbase2 b1 b2 82k
Rbase3 b2 base 82k
Rbase0 base 0 3.9k
Remit1 raw e1 110k
Remit2 e1 e2 110k
Remit3 e2 cath 110k
Dbe cath base beprotect
.model beprotect D(Is=3n Rs=2)
Xref cath fb 0 ATL431LI_TRANS
Rfb1 out fb1 {rf}
Rfb2 fb1 fb2 499k
Rfb3 fb2 fb 499k
Rbottom fb 0 {rb}
Ccomp cath fb {comp}
Cout out 0 100n
Iload out 0 {load}
{extra}
{model}
.end"""


def run_dc(circuit):
    sp.load(circuit)
    sp.cmd('op')
    def v(name): return float(sp.vector('v('+name+')')[0])
    result = dict(out_V=v('out'), gate_source_V=v('gp')-v('src'),
                  reference_cathode_V=v('cath'), cascode_Vce=v('col')-v('cath'),
                  raw_total_A=-float(sp.vector('i(vraw)')[0]))
    sp.cmd('destroy all')
    return result


def step(model, comp):
    load = 'PWL(0 .00123 .002 .00123 .00201 .083 .005 .083 .00501 .00123 .01 .00123)'
    sp.load(deck(model,471.4,load,comp=comp))
    sp.cmd('save v(out) v(gp) v(src) v(cath)')
    sp.cmd('tran 1u .010 0 1u')
    time = np.array(sp.vector('time'))
    assert time[-1] >= .009999
    out = np.array(sp.vector('v(out)'))
    def span(start,end):
        portion=out[(time>=start)&(time<=end)]
        return [float(min(portion)),float(max(portion))]
    results = dict(compensation=comp,step_min_max_V=span(.002,.009999),
                loaded_final_V=span(.0045,.005),recovered_V=span(.009,.009999))
    sp.cmd('destroy all')
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model',type=Path)
    model = reference_model(parser.parse_args().model)
    sp.load('ATL reference control\nVs raw 0 12\nRbias raw fb 10k\nXref fb fb 0 ATL431LI_TRANS\n'+model+'\n.end')
    sp.cmd('op')
    control = float(sp.vector('v(fb)')[0])
    assert 2.487 < control < 2.512
    sp.cmd('destroy all')
    dc = []
    for raw, amps, vt, beta in product((356,376,385,426.4,471.4),(.00123,.028,.0574,.083),
                                      (2.5,4.5),(10,80)):
        r = run_dc(deck(model,raw,amps,vt,beta))
        assert 0 < r['out_V'] <= raw and 2.5<r['reference_cathode_V']<36, (raw,amps,vt,beta,r)
        dc.append(dict(raw_V=raw,load_A=amps,vt_V=vt,beta=beta,**r))
    faults = []
    for fault in ('none','pass_short','sense_top_open','sense_bottom_open','shunt_open'):
        r = run_dc(deck(model,471.4,.00123,fault=fault))
        faults.append(dict(fault=fault,**r))
    traces = [step(model,c) for c in ('220p','2.2n','22n')]
    RESULT.write_text(json.dumps(dict(checkpoint='CB-297',hardware_verified=False,
        reference_sha256=MODEL_SHA,control_V=control,dc=dc,faults=faults,steps=traces),indent=2)+'\n')
