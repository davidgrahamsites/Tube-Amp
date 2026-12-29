"""Relate the five fixed-trim winding assumptions to one loose transformer record."""
from pathlib import Path
from hashlib import sha256
from math import pi,degrees
from cmath import phase
from itertools import product
import json
import sys
import loose_fixture as loose

E=loose.E
sys.path.insert(0,str(E.parents[1]/'tools'))
import spice_runtime as sp

FREQ=(1000,10000,20000)
CASES=(6,30,31,32,33)
REF=1000
RATIO=loose.N


def circuit(leak,extra,both):
    """Build the isolated winding, high-side shunt, fixed generator and matched probe pair."""
    nodes=f"""Compare loose transfer, source held
Vac open 0 DC 0 AC 1
Rs open low {loose.RIGOL}
Rlo low n {loose.RLO}
Lleak n mag {leak:.17g}
Lm mag 0 {loose.MODEL['assumed_low_H']}
Eideal x b mag 0 {RATIO:.17g}
Vsense x high 0
Freflect mag 0 Vsense {RATIO:.17g}
Rhi high p {loose.RHI}
Rfixture p b 50k
Cfixture p b 2.7n
"""
    if extra:nodes+=f"Cwind p b {extra}p\n"
    if both:
        nodes+="R1 p 0 10meg\nC1 p 0 20p\nR2 b 0 10meg\nC2 b 0 20p\n"
    else:
        # A single numerical anchor sets the arbitrary common potential of a floating port.
        nodes+="Ranchor b 0 1e12\nR1 low 0 10meg\nC1 low 0 20p\n"
    return nodes+".end\n"


def solve(deck):
    sp.logs.clear()
    sp.load(deck)
    try:
        sp.cmd("ac lin 20 1000 20000")
        channels=[sp.vector(k) for k in ("frequency","v(low)","v(p)","v(b)")]
        assert all(len(q)==20 for q in channels)
        return {round(f.real):(x,p-b,p+b) for f,x,p,b in zip(*channels,strict=True) if round(f.real) in FREQ}
    finally:
        sp.cmd("destroy all")
        sp.cmd("remcirc")


def by_hand(freq,leak,extra,mag=.1,load=50000.,nf=2.7,tip_pf=20.):
    """Return the indicated complex gain at a constant source setting, including probe changes."""
    s=2j*pi*freq
    tip=1./1.e7+s*tip_pf*1.e-12
    def transfer(one):
        termination=1./load+s*(nf*1.e-9+extra*1.e-12)+(0 if one else tip/2)
        copper=1+loose.RHI*termination
        load_admittance=1/(s*mag)+RATIO**2*termination/copper
        branch=1+(loose.RLO+s*leak)*load_admittance
        drive=branch+loose.RIGOL*(load_admittance+(tip*branch if one else 0))
        return branch/drive,RATIO/copper/drive
    a,_=transfer(True)
    b,c=transfer(False)
    return a,b,c,c/a


def band(values):
    return [min(values),max(values)]


def test(idx,src):
    info=src['scenario']
    l=info.get('adjust',{}).get('Lleak',loose.MODEL['leakage_low_uH']*1.e-6)
    c=info.get('high_pF',0)
    decks=[circuit(l,c,b) for b in (False,True)]
    first,second=map(solve,decks)
    points={}
    tolerances=list(product((.1,.15),(49500.,50500.),(2.565,2.835),(10.,20.,30.)))
    trials=[[abs(by_hand(freq,l,c,*p)[3]) for freq in FREQ] for p in tolerances]
    for j,f in enumerate(FREQ):
        a,b,y,g=by_hand(f,l,c)
        other=second[f][1]/first[f][0]
        delta=max(abs(a-first[f][0]),abs(b-second[f][0]),abs(y-second[f][1]),abs(g-other))
        assert abs(second[f][2])<1.e-6 and delta<1.e-7,(idx,f,delta,second[f][2])
        bounds=band([z[j] for z in trials])
        assert bounds[0]<=abs(g)<=bounds[1]
        points[str(f)]=dict(indicated_VV=abs(g),phase_in_model_deg=degrees(phase(g)),
            during_to_before=abs(b/a),grid_VV=bounds,normalized_grid=band([z[j]/z[0] for z in trials]),
            max_complex_delta=delta)
    return dict(index=idx,leak_uH=round(l*1e6,5),high_pF=c,prior_pair_pF=src['timing_pF'],
        earlier_tight_margin_V=src['with_step']['smallest_V'],points=points,
        decks=[sha256(d.encode()).hexdigest() for d in decks],scenarios=len(trials))


def collect():
    hashes={}
    def read(name):
        k=E/(name+'.json')
        hashes[k.name]=sha256(k.read_bytes()).hexdigest()
        return json.loads(k.read_text())
    ref=read('loose-fixture')
    decision=read('trim-decision')
    assert not decision['automatic_selection'] and not ref['release']
    assert ref['model']==loose.MODEL and ref['source_ohm']==50. and ref['frequency_Hz']==REF
    rows=[]
    for idx in CASES:
        src,=[q for q in decision['details'] if q['source_index']==idx and q['plan']=='tight']
        data=read('joint-lc-'+str(idx))
        assert data['scenario']==src['scenario']
        assert src['timing_pF']==[round(v*1.e12,5) for v in data['cap_nominal'][5:7]]
        rows.append(test(idx,src))
    for k,point in enumerate((ref['pair']['apparent_gain'],*ref['higher_impedance']['apparent_gain'])):
        direct=rows[0]['points']['1000']
        assert abs(point-[direct['indicated_VV'],*direct['grid_VV']][k])<1.e-11
    assert len({tuple(q['prior_pair_pF']) for q in rows})==5
    groups={}
    for hz in FREQ:
        data=[q['points'][str(hz)] for q in rows]
        values=[q['indicated_VV'] for q in data]
        common=[max(q['grid_VV'][0] for q in data),min(q['grid_VV'][1] for q in data)]
        groups[str(hz)]=dict(indicated_VV=band(values),span_pct=100*(max(values)-min(values))/values[0],
            common_envelope=common if common[0]<=common[1] else None)
    assert groups['1000']['common_envelope']
    for k in (Path(__file__),Path(sp.__file__),Path(loose.__file__),loose.INPUT):
        hashes[k.name]=sha256(k.read_bytes()).hexdigest()
    return dict(hardware_verified=False,release=False,automatic_selection=False,rows=rows,
        comparison=groups,hashes=hashes,scope='Linear AC calculation in a separate loose fixture. High-side capacitance is a shunt across P and B. Equal probes. Compare the earlier five filter trials. The endpoints do not cover all windings or all errors. A model phase is not a measurement. No added bench step or change to the selected circuit.')


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--write'])
    study=collect()
    f=E/'loose-options.json'
    raw=json.dumps(study,indent=1,allow_nan=False)+'\n'
    if sys.argv[1]=='--write':f.write_text(raw)
    assert f.read_text()==raw
    print(study['comparison'])
