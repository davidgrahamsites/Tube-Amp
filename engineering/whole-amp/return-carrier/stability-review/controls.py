"""Separate sensitivity and quiescent comparisons for the T05-G study."""
import argparse
from itertools import product
import json
from pathlib import Path
import board
import solver
from analysis import metrics
from run_review import normalize, RAILS, inputs

OUT=board.HERE/'evidence/controls.json'


def idle(deck,lib):
    net,_,_=solver.circuit(deck,lib,'A',step=True)
    solver.load(net)
    sp=solver.sp
    sp.cmd('op')
    v={k:float(sp.vector(f'v({k})')[-1]) for k in solver.NODES}
    solver.verify_dc(v)
    rail={k:-float(sp.vector(f'i(v{k})')[-1]) for k in ('va','vp')}
    solver.clear()
    return dict(VA_A=rail['va'],VP_A=rail['vp'],EQMID_V=v['eqmid'],EQ_OUT_V=v['eq_out'])


def variants(base):
    """All changes in temporary SPICE strings. G and the follow-up trial stay unchanged."""
    yield 'G',base
    assert 'R17 MID_RAW BIAS5 10k' in base
    for ohm in (1000,100):
        yield f'R17_{ohm}',[s.replace('R17 MID_RAW BIAS5 10k',f'R17 MID_RAW BIAS5 {ohm}') for s in base]
    # Keep pin 6 on the amplifier side. Leave R119 at pin 7, move the other loads and add 3 pF on the pin side.
    for ohm in (47,100,220):
        deck=[s.replace('EQMID ','EQLOAD ') if not s.startswith('R119 ') else s for s in base]
        yield f'output_{ohm}',deck+[f'Risol EQMID EQLOAD {ohm}','Cleft EQMID 0 3p']
    yield 'BIAS5_47p',base+['Cbypass BIAS5 0 47p']
    yield 'fixed_C4_C5_C7_C8_only',[s for s in base if s.split()[0] not in ('C6','C9')]


def crosscheck(deck,lib,which):
    import numpy as np
    sp=solver.sp
    net,out,pin=solver.circuit(deck,lib,which)
    f,z,bias,_=solver.sweep(deck,lib,which)
    # Independent two-port method. Clamp both sides at the shared DC operating point.
    columns=[]
    for col in (0,1):
        test=solver.lp.append_elements(net,[f'Veport {out} 0 DC {bias[out]:.16g} AC {1-col}',
                                              f'Vfport {pin} 0 DC {bias[out]:.16g} AC {col}'])
        solver.load(test)
        sp.cmd('op')
        solver.verify_dc({k:float(sp.vector(f'v({k})')[-1]) for k in solver.NODES})
        sp.cmd('ac dec 100 10 100Meg')
        assert np.array_equal(f,np.real(sp.vector('frequency')))
        columns.append([-np.array(sp.vector(f'i({s})')) for s in ('veport','vfport')])
        solver.clear()
    (a,c),(b,d)=columns
    y=(b+c)/(a+d)
    return dict(loop=metrics(f,y),max_fraction=float(max(abs(y/z-1))))


def run(path):
    parts=board.board()
    stray=board.shunts(parts)
    lib,sha=solver.model(path)
    rows=[]
    for (va,vp),heavy,src in product(RAILS,(False,True),(100,1000000)):
        d=board.fixture(parts,stray,va,vp,src,heavy)
        r={v:idle(board.trial(d,vp,v,heavy),lib) for v in ('G','feedback')}
        delta={k:r['feedback'][k]-val for k,val in r['G'].items()}
        rows.append(dict(VA_V=va,VP_V=vp,heavy=heavy,source_ohm=src,delta=delta,**r))
    va,vp=RAILS[0]
    heavy=board.fixture(parts,stray,va,vp,100,True)
    cov={}
    for name,d in variants(board.trial(heavy,vp,'G',True)):
        f,z,_,_=solver.sweep(d,lib,'B')
        cov[name]=metrics(f,z)
    check={v+u:crosscheck(board.trial(heavy,vp,v,True),lib,u) for v,u in product(("G","feedback"),"AB")}
    tol=[]
    for heavy_case,src,rf,rg,c in product((False,True),(100,1000000),(494.01,503.99),
                                           (494.01,503.99),(1.98,2.42)):
        d=board.trial(board.fixture(parts,stray,va,vp,src,heavy_case),vp,'feedback',heavy_case)
        # Keep the physical topology identifier used by circuit(). Replace only after wiring.
        net,out,pin=solver.circuit(d,lib,'B')
        net=net.replace('Rfb EQMID FB 499',f'Rfb EQMID FB {rf}')
        net=net.replace('Rleg FB COMP 499',f'Rleg FB COMP {rg}')
        net=net.replace('Cleg COMP 0 2.2n',f'Cleg COMP 0 {c}n')
        q=solver.lp.injections(net,out,pin)
        f,v,_=solver.ac(q['voltage'],out,100)
        _,i,_=solver.ac(q['current'],out,100)
        m=metrics(f,solver.lp.return_ratio(v,i,out))
        tol.append(dict(heavy=heavy_case,source_ohm=src,Rfb_ohm=rf,Rleg_ohm=rg,Cleg_nF=c,loop=m))
    files=inputs()
    for path in [Path(__file__).resolve(),board.WHOLE/'revision-b/return-safing/fit.html',
                 board.G.parent/'revision-e/analysis/pilot_e.py']:
        files[str(path.relative_to(board.WHOLE))]=board.digest(path)
    return dict(hold=True,release=False,TI_sha256=sha,files=files,
                idle=rows,Y_matrix=check,alternatives_B_low_heavy_100ohm=cov,feedback_B_low_tolerance=tol)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--save',action='store_true')
    group.add_argument('--check',action='store_true')
    parser.add_argument('--model',type=Path)
    args=parser.parse_args()
    print('T05-G stability-review controls.py',flush=True)
    result=normalize(run(args.model))
    if args.save:
        OUT.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    else:
        assert result==board.read(OUT)
    print(len(result['idle']),'idle pairs,',len(result['feedback_B_low_tolerance']),'trial corners')

