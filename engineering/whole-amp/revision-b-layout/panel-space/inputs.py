"""Read only the combined native drawings and the reviewed mating dimensions."""
from pathlib import Path
from itertools import combinations
import json,sys,re
from shapely import box,Point,LineString,Polygon
from shapely.affinity import translate
D=Path(__file__).resolve().parent
L=D.parent
E=D/'evidence'
ROOT=L/'mated-review'
PROOF=L/'installed-heat/evidence/revised.json'
sys.path.insert(0,str(L/'board-fit'))
import upright as mf
import lid as cap
import native as n
from native import sha,read
from upright import q,xy
from lid import physical
HOLD=dict(release=False,assembly_verified=False,hardware_verified=False,operation_authorized=False)
PARTS=n.D/'upright.json'


def source():
    files=[Path(__file__),PROOF,PARTS,mf.SRC,n.FILM,n.SHELL,n.TRIAL,cap.SOCKET,cap.HARNESS,
        Path(n.__file__),Path(mf.__file__),Path(cap.__file__),Path(cap.a.__file__),
        *[mf.HI/k for k in ('wire-dressing.json','connector-contract.json','wire-candidates.json')]]
    return {str(k.relative_to(n.W.parent)):sha(k) for k in files}


def native():
    spec=read(PROOF)
    assert not any(spec[k]for k in ('release','hardware_verified','operation_authorized'))
    assert spec['replay'] and all(sha(ROOT/k)==v for k,v in spec['candidate'].items())
    board=n.board(dict(spec,readback=spec['boards']['main']),'main',ROOT)
    assert len(board['parts'])==140
    path=ROOT/'main/Main_B.kicad_pcb'
    pins,_=cap.pads(path)
    assert len(pins)==25
    return path,board,pins


def frame():
    study=read(n.FILM)['control_panel_study']
    config=read(n.TRIAL)
    shell=read(n.SHELL)
    assert study['frame_to_cabinet_transform'] is None
    assert not study['assembled_fit_verified']
    assert study['screen_frame_mm']==[307,53]and len(study['controls'])==10
    assert shell['outer_xyz']==[440,130,85] and shell['wall']==study['metal_thickness_study_mm']==2
    assert config['main']==[30.5,3.25,64.4]and config['top_reserve']==2
    return study,config,shell


def headers(path,parts,pins):
    s=read(mf.SRC)
    wiring=read(cap.HARNESS)['interfaces']
    rects=mf.envelope(s['header'],s['plug'],s['trial'])
    base=read(PARTS)
    assert rects==base['local_rectangles']
    # Add 0.25 mm on both side faces to the earlier sensitivity case.
    severe=mf.envelope(s['header'],s['plug'],dict(s['trial'],side_extension=.50))
    assert severe['stress']==[-4.075,-2.72,7.075,8.84]
    results={}
    for text in re.findall(r'\n\t\(footprint .+?\n\t\)',path.read_text(),re.S):
        if mf.FP not in text:continue
        h=n.parse(text)
        ref=mf.props(h)['Reference']
        pot=mf.props(h)['Value']
        raw,pegs=mf.validate(h,wiring[pot],s['header'])
        row=mf.project(ref,parts,severe,s['neighbors'])
        assert not row['neighbors']
        shape=box(*row['bounds']['stress'])
        least=min((q(shape.distance(box(*b['yard']))),k) for k,b in parts.items()if k!=ref and b['yard'])
        x,y=parts[ref]['at']
        assert xy(parts[ref]['at'])==xy(pins[ref]['1'])
        assert all(xy([x+u,y+v])==xy(pins[ref][str(j)])for j,(u,v)in enumerate(raw,1))
        row.update(close=least,contacts=wiring[pot]['contacts'],pot=pot,pins={i:xy(z)for i,z in pins[ref].items()})
        results[ref]=row
    assert sorted(results)==mf.REFS and all(k['contacts'][3]=='-'for k in results.values())
    return results
