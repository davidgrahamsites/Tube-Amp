"""Bracket both H loops at the selected part limits. Keep controls outside the main grid."""
from itertools import product
import probe as p
from probe import h,ti,sp,np


def admittance(deck,lib,unit):
    net,out=p.circuit(deck,lib,unit)
    # Independent clamped dual-port extraction at the solved bias.
    drives=ti.lp.injections(net,out,'pin')
    f,v,bias=ti.ac(drives['voltage'],out,100)
    _,i,_=ti.ac(drives['current'],out,100)
    z=ti.lp.return_ratio(v,i,out)
    columns=[]
    for col in (0,1):
        test=ti.lp.append_elements(net,[f'Veport {out} 0 DC {bias[out]:.16g} AC {1-col}',
                                          f'Vfport pin 0 DC {bias[out]:.16g} AC {col}'])
        ti.load(test)
        sp.cmd('op')
        ti.verify_dc({k:float(sp.vector(f'v({k})')[-1]) for k in ti.NODES})
        sp.cmd('ac dec 100 10 100Meg')
        assert np.array_equal(f,np.real(sp.vector('frequency')))
        columns.append([-np.array(sp.vector(f'i({s})')) for s in ('veport','vfport')])
        ti.clear()
    (a,c),(b,d)=columns
    y=(b+c)/(a+d)
    return dict(loop=h.analysis.metrics(f,y),max_fraction=float(max(abs(y/z-1))))


def run(parts,area,old,lib):
    rows=[]
    controls=[]
    checks=[]
    extremes=list(product((.999,1.001),(.999,1.001),(.95,1.05)))
    for state in p.STATES:
        for scales in extremes:
            d=h.fixture(parts,area,state,factors=scales)
            for unit in 'AB':
                loop=p.sweep(d,lib,unit)
                rows.append(dict(**p.key(state),unit=unit,scales=scales,loop=loop))
        print(state,'total corner sweeps',len(rows),flush=True)
    # Repeat both limiting phase margins with tighter sampling and a clamped probe.
    for unit in 'AB':
        r=min((v for v in rows if v['unit']==unit),key=lambda v:v['loop']['minimum_phase_deg'])
        state=tuple(r[k] for k in p.key(p.STATES[0]))
        d=h.fixture(parts,area,state,factors=r['scales'])
        checks.append(dict(row=rows.index(r),fine=p.sweep(d,lib,unit,400),
             independent=admittance(d,lib,unit),step_40ns=p.pulse(d,lib,unit),
             step_10ns=p.pulse(d,lib,unit,10)))
        print(unit,'independent check',checks[-1],flush=True)
    state=p.STATES[2]
    assert state==(11.451,14.25,True,100)
    for r17 in (10000,1000,100):
        d=h.fixture(parts,area,state,r17=r17)
        controls.append(dict(**p.key(state),R17_ohm=r17,loop=p.sweep(d,lib,'B'),step=p.pulse(d,lib,'B')))
    # The area method omits the single via and fringing. Apply separate total FB loads.
    loading=[]
    for state in p.STATES[:4]:
        for fb in (3,6,15):
            d=h.fixture(parts,area,state,fb=fb)
            loading.append(dict(**p.key(state),FB_pF=fb,loop=p.sweep(d,lib,'B')))
    print('R17 control and added FB loading complete',flush=True)
    return dict(files=h.sources('corners.py'),order=['R219','R220','C148'],
                part_limits_percent=[.1,.1,5],rows=rows,checks=checks,R17_control=controls,
                FB_sensitivity=loading)


if __name__=='__main__':
    print('feedback-recheck corners.py',flush=True)
    p.script(run,'corners.json')

