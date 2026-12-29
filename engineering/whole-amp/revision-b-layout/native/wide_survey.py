"""Use KiCad to read the full Main change. Do not write a board or alter the source survey."""
from pathlib import Path
from collections import Counter
import sys
from survey import k,feature,sha,read,dump,E,pcb
from vent_cut import CENTERS,SHIFT,DIAMETER
from vent_wide import MOVE,FILL

CHECK=E/'main-wide-audit.json'
GEO=E/'main-wide-geometry.json'


def native(path,record):
    b=k.LoadBoard(str(path))
    ref=read(E/'main-geometry.json')
    parts={fp.GetReference():feature(fp)for fp in b.GetFootprints()}
    assert b.GetCopperLayerCount()==6
    assert sha(pcb('main'))==ref['pcb_hash']
    assert set(parts)-set(ref['parts'])=={'R145','R146'} and len(parts)==140
    changed={r for r,row in ref['parts'].items()if parts[r]!=row}
    previous=read(E/'main-vent-geometry.json')['parts']
    changed_now={r for r in parts if parts[r]!=previous[r]}
    assert changed_now==set(MOVE),changed_now
    assert changed==set(SHIFT)|set(MOVE)|{'C141','R22'},changed
    assert record['fill_radius_mm']==FILL and record['diameter_mm']==DIAMETER
    for refname,(ax,ay,x,y,a) in MOVE.items():
        prior=previous[refname]
        now=parts[refname]
        assert prior['origin']==[ax,ay,a] and now['origin']==[x,y,a]
        for old,new in zip(prior['pads'],now['pads']):
            assert old[:2]==new[:2] and old[4:]==new[4:]
            assert abs(old[2]-ax-new[2]+x)<1.e-6 and abs(old[3]-ay-new[3]+y)<1.e-6
    for a,c in [('R146','R21'),('R145','R22')]:
        assert [r[:2]for r in parts[a]['pads']]==[r[:2]for r in parts[c]['pads']]
    profile=ref['outline']
    contour=Counter((tuple(a),tuple(c))for a,c in zip(profile,profile[1:]+profile[:1]))
    outline=[]
    centers=[]
    for g in b.GetDrawings():
        if g.GetLayer()!=k.Edge_Cuts:continue
        if g.GetShape()==k.SHAPE_T_CIRCLE:
            centers.append([*k.ToMM(g.GetCenter()),k.ToMM(g.GetRadius())])
        else:
            assert g.GetShape()==k.SHAPE_T_SEGMENT
            outline.append((tuple(k.ToMM(g.GetStart())),tuple(k.ToMM(g.GetEnd()))))
    assert Counter(outline)==contour
    assert sorted(centers)==sorted([*p,DIAMETER/2]for p in CENTERS.values()),centers
    planes=[]
    for z in b.Zones():
        if z.GetIsRuleArea():continue
        assert z.GetFilledArea()>0
        planes.append(dict(name=z.GetNetname(),layer=b.GetLayerName(z.GetLayer()),
                           filled_mm2=round(z.GetFilledArea()*1.e-12,4)))
    assert len(planes)==6 and len([q for q in planes if q['name']=='GND'])==2
    vias=sum(isinstance(v,k.PCB_VIA)for v in b.GetTracks())
    assert vias==13 and len(b.GetTracks())-vias==632
    assert record['pcb']==sha(path) and not record['release']
    audit=dict(pcb_hash=sha(path),planes=planes,source_hash=ref['pcb_hash'],edge_circles=sorted(centers),
        subject_count=len(parts),pads=sum(len(r['pads'])for r in parts.values()),changed=sorted(changed),moved_since_vent=sorted(changed_now),
        moved_y_mm={r:parts[r]['origin'][1]for r in sorted(changed)},tracks=len(b.GetTracks())-vias,vias=vias,
        checks=record['checks'],release=False,hardware_verified=False,
        inputs={p.name:sha(p)for p in [Path(__file__),Path(__file__).with_name('survey.py'),
                    Path(__file__).with_name('vent_cut.py'),Path(__file__).with_name('vent_wide.py'),
                    E/'main-vent-geometry.json',E/'main-geometry.json']})
    geo=dict(pcb_hash=sha(path),outline=profile,layers=ref['layers'],parts=parts,edge_circles=sorted(centers),
             release=False,hardware_verified=False)
    return audit,geo


def run(path,receipt,check):
    before=sha(path)
    audit,geo=native(path,read(receipt))
    assert sha(path)==before
    if check:assert read(CHECK)==audit
    else:dump(CHECK,audit)
    geo.update(audit_hash=sha(CHECK))
    if check:assert read(GEO)==geo
    else:dump(GEO,geo)
    print('wide_survey.py',audit['pcb_hash'],audit['changed'],audit['pads'],audit['edge_circles'],flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),'--check'in sys.argv)
