"""Recompute parallel-plate loading from the refilled Drive geometry and local V3 model."""
from pathlib import Path
from unittest.mock import patch
from shapely import box
import sys
import split_stack as twin
import spread_cap as field
import spread_signal as triode
from mesh import read,sha,E,dump,actual,geometry

DR='DR_CF'
REGION=box(200,34,277,82)


def overlap(a,b,core):
    with patch.object(field,'REGION',REGION):
        first=field.layers(a,core)
        second=field.layers(b,core)
    out=[]
    for er in field.MATERIAL:
        pairs=[]
        for q in (first,second):
            vals,_=field.caps(q,a.stackup.copper,er)
            pairs.append({k:float(v)for k,v in vals.items() if DR in k.split(' ↔ ')})
        delta={k:pairs[1].get(k,0.)-pairs[0].get(k,0.) for k in sorted(set(pairs[0])|set(pairs[1]))}
        out.append(dict(er=er,prior=pairs[0],trial=pairs[1],delta_pF=delta,
            extra_pF=sum(delta.values()),added_only_pF=sum(max(0,v)for v in delta.values())))
    return out


def run(folder,fixture):
    path,info=twin.verify(folder)
    a=actual('main')
    b=twin.load_board(path)
    core=geometry('main',a)[0]
    caps=overlap(a,b,core)
    C=max(k['added_only_pF'] for k in caps)
    assert C>0 and abs(C-max(k['extra_pF'] for k in caps))<5.
    print('split_field.py',C,caps[-1]['delta_pF'],flush=True)
    deck,q=triode.make(fixture,220,64,'drive')
    raw=E/'loss-waves-220-128.json'
    base=read(raw)['windows'][-1]
    volts=base['nodes']['b_pre']['mean']
    mean=base['cards']['R22']['mean_V']
    cases={}
    for load in (False,True):
        group,inc=triode.section(deck,volts,load)
        rec=triode.transfer(group,dict(split=C,five_times=5*C),mean)
        cases['shunt' if load else 'open']=rec
        print('split_field.py',load,rec['cases']['split'],flush=True)
    files=[Path(x.__file__)for x in (twin,field,triode)]+[Path(__file__),raw,inc,Path(triode.__file__).with_name('profiles.py')]
    dump(E/'split-field.json',dict(model={p.name:sha(p) for p in files},original=info['source'],
         candidate=info['pcb'],box_mm=list(REGION.bounds),overlap=caps,tests=cases,
         fixture=q['fixture'],hardware_verified=False,release=False,
         note='Include overlap of DR_CF in the indicated Main window with all visible foil. Do not subtract lost capacitance in the gain check. Replace all added capacitance by shunt to AC ground. Use five times that as a sensitivity only. Exclude fringing, body-to-body and chassis capacitance. Local V3 circuit at the warm 220 V rail.'))


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
