"""Build a signed capacitance matrix for three complete signal nets."""
import sys,json
from dataclasses import asdict
from pathlib import Path
import numpy as np
import copper as c
from charge import EPS0,Medium,solve
from copper import HERE,PORTS,NODES,native

# Avoid coincident grid centers on 25 µm fabrication coordinates.
A=(.137,.293)
B=(-.363,-.207)
C=(.387,-.457)
D=(-.113,.043)
OPEN=Medium()
COVER=Medium(cap=.01,coating_er=3.3)
CASES={
 'coarse':(.1,A,OPEN,False),'middle':(.05,A,OPEN,False),
 'fine':(.025,A,OPEN,False),'shift':(.025,B,OPEN,False),
 'cover':(.025,A,COVER,False),'cover-shift':(.025,B,COVER,False),
 'thin':(.05,A,Medium(foil=0.),False),'window':(.05,A,OPEN,True),
 'vertical':(.05,A,Medium(steps=4),False),
 'ceiling':(.05,A,Medium(above=10.),False),
 'gap-180':(.05,A,Medium(gap=.18),False),
 'gap-220':(.05,A,Medium(gap=.22),False),
 'er-4':(.05,A,Medium(er=4.),False),
 'er-5':(.05,A,Medium(er=5.),False),
 'cover-middle':(.05,A,COVER,False),
 'fine-3':(.025,C,OPEN,False),'fine-4':(.025,D,OPEN,False),
 'cover-3':(.025,C,COVER,False),'cover-4':(.025,D,COVER,False),
}


def scope():
    files=[Path(__file__),HERE/'charge.py',HERE/'copper.py',native.BOARD,Path(native.__file__)]
    return {p.name:native.sha(p) for p in files}


def simulate(src,key):
    h,shift,m,large=CASES[key]
    labels,stats=c.grid(src,h,shift,large)
    rows={}
    for i,k in enumerate(PORTS,1):
        terms,check=solve(labels,h,m,i,len(NODES))
        diag=terms[i]
        pairs={n:float(-terms[j]) for j,n in enumerate(NODES,1) if j!=i}
        plate=EPS0*stats['port_area_mm2'][k]*m.er/m.gap
        assert abs(sum(pairs.values())+check['plane_pF']-diag)<1.e-7
        rows[k]=dict(self_pF=float(diag),mutual_pF=pairs,area_plate_pF=plate,**check)
        print('matrix.py',key,k,check['iterations'],round(diag,6),round(check['plane_pF'],6),flush=True)
    rec=max(abs(rows[i]['mutual_pF'][j]-rows[j]['mutual_pF'][i]) for i in PORTS for j in PORTS if i!=j)
    assert rec<1.e-7
    return dict(case=key,grid=stats,medium=asdict(m),max_reciprocity_pF=rec,rows=rows,
            physical_measurement=False,release=False,sources=scope())


def main(folder,wanted):
    src=c.extract()
    root=Path(folder).resolve()/'t05-field'
    assert HERE.parents[3] not in root.parents
    root.mkdir(exist_ok=True)
    stamp=scope()
    for key in wanted or CASES:
        path=root/(key+'.json')
        if path.is_file() and native.read(path)['sources']==stamp:
            continue
        record=simulate(src,key)
        assert stamp==scope()
        path.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main(sys.argv[1],sys.argv[2:])
