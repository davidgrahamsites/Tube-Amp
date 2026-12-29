"""Estimate the parallel-plate capacitance change caused by each R22 heat-spreader trial."""
from collections import defaultdict
from pathlib import Path
import sys
import math
import json
from shapely import box,Polygon,union_all
from mesh import geometry,actual,read,sha,E
from spreader import variant
from adapter import pcb

EPS0=8.8541878128e-12
MATERIAL=(3.91,4.16,4.60)
DR='DR_CF'
REGION=box(228.,50.,241.,61.)


def layers(b,core):
    keep=REGION.intersection(core)
    groups={k:defaultdict(list) for k in b.copper_layers}
    def take(k,a):
        if a.geom.intersects(keep):groups[k][a.net or 'unassigned'].append(a.geom.intersection(keep))
    for v in b.vias+b.pads():
        if getattr(v,'kind',None)=='np_thru_hole':continue
        for name in v.layers:take(name,v)
    for obj in b.tracks+b.arcs:take(obj.layer,obj)
    for z in b.zones:
        for k,v in z.fills.items():
            if v.intersects(keep):groups[k][z.net].append(v.intersection(keep))
    return {k:{n:union_all(q) for n,q in row.items()} for k,row in groups.items()}


def caps(foils,stack,er):
    # Visibility stops at the first metal in each vertical column. Subtract the old field.
    names=list(foils)
    assert names==[v.name for v in stack]
    terms=defaultdict(float)
    overlap=[]
    for i,layer in enumerate(names):
        for first,seed in foils[layer].items():
            remaining=seed
            for j in range(i+1,len(names)):
                if remaining.area<1.e-9:break
                other=names[j]
                distance=stack[i].z_mm-stack[j].z_mm-(stack[i].thickness_mm+stack[j].thickness_mm)*.5
                assert distance>.05
                for second,element in foils[other].items():
                    if remaining.disjoint(element):continue
                    a=remaining.intersection(element).area
                    if first!=second and a>1.e-8:
                        key=' ↔ '.join(sorted([first,second]))
                        value=EPS0*er*a/distance*1.e9
                        terms[key]+=value
                        if DR in (first,second):
                            overlap.append(dict(key=key,first=layer,second=other,area_mm2=a,gap_mm=distance,pF=value))
                    remaining=remaining.difference(element)
    return terms,overlap


def response(cpf,r):
    x=2*math.pi*20000.*r*cpf*1.e-12
    return dict(R_ohm=r,at_20k_dB=-10*math.log10(1+x*x),phase_deg=-math.degrees(math.atan(x)))


def compare(folder):
    board=actual('main')
    core,_,_,_=geometry('main',board)
    current=layers(board,core)
    records={}
    for kind in ('buried','surface','mixed'):
        _,info=variant(folder,kind)
        new={k:dict(v) for k,v in current.items()}
        nominal={}
        for k,z in info['change'].items():
            metal=union_all([Polygon(rings[0],rings[1:]) for rings in z['outlines_mm']])
            assert REGION.contains(metal) and abs(metal.area-z['additional_mm2'])<1.e-5
            for who,old in new[k].items():
                if who!=DR:assert metal.intersection(old).area<1.e-5,(who,k)
            # Thermal trials reduce etched track width. Remove the same-net overlap again at nominal width.
            nominal[k]=metal.difference(new[k].get(DR,Polygon())).area
            assert 0<nominal[k]<=metal.area+1.e-5
            new[k][DR]=metal.union(new[k].get(DR,Polygon()))
        trials=[]
        for er in MATERIAL:
            initial,_=caps(current,board.stackup.copper,er)
            changed,areas=caps(new,board.stackup.copper,er)
            diff={k:changed[k]-initial[k] for k in sorted(set(initial)|set(changed)) if abs(changed[k]-initial[k])>1.e-8}
            added={k:v for k,v in diff.items() if DR in k.split(' ↔ ')}
            total=sum(added.values())
            assert total>0 and min(added.values())>-1.e-7
            trials.append(dict(er=er,extra_pF=total,change_pF=diff,projections=areas,
                response=[response(total,r) for r in (1000.,10000.,100000.)]))
        assert abs(trials[0]['extra_pF']/trials[-1]['extra_pF']-MATERIAL[0]/MATERIAL[-1])<1.e-6
        records[kind]=dict(nominal_extra_mm2=nominal,board=info['trial'],tests=trials)
        print('spread_cap.py',kind,trials[-1]['change_pF'],trials[-1]['response'][0],flush=True)
    deps=[Path(__file__),Path(__file__).with_name('spreader.py'),pcb('main'),E/'main-geometry.json']
    case=dict(inputs={f.name:sha(f) for f in deps},net=DR,eps0=EPS0,revisions=records,hardware_verified=False,
        release=False,source='https://jlcpcb.com/impedance',scope='Actual KiCad copper, nominal layer spacing. Constant effective permittivity trials. Ignore fringe fields, mask and external enclosure. Each pole estimate assumes one resistor source and the other conductor at AC ground. No insulation decision.')
    (E/'r22-capacitance.json').write_text(json.dumps(case,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':compare(Path(sys.argv[1]))
