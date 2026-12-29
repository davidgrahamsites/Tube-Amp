"""Use KiCad to read the full Main change. Do not write a board or alter the source survey."""
from pathlib import Path
from collections import Counter
import sys
from survey import k,feature,sha,read,dump,E,pcb
from vent_cut import CENTERS,SHIFT,DIAMETER

CHECK=E/'main-vent-audit.json'
GEO=E/'main-vent-geometry.json'


def native(path,record):
    b=k.LoadBoard(str(path))
    ref=read(E/'main-geometry.json')
    parts={fp.GetReference():feature(fp)for fp in b.GetFootprints()}
    assert b.GetCopperLayerCount()==6
    assert sha(pcb('main'))==ref['pcb_hash']
    assert set(parts)-set(ref['parts'])=={'R145','R146'} and len(parts)==140
    changed={r for r,row in ref['parts'].items()if parts[r]!=row}
    assert set(SHIFT)<=changed and not changed-set(SHIFT)-{'R21','R22','C141'},sorted(changed)
    for r,(x,y,to)in SHIFT.items():
        a,c=parts[r],ref['parts'][r]
        assert a['origin'][:2]==[x,to] and c['origin'][:2]==[x,y]
        for p,q in zip(a['pads'],c['pads']):
            assert p[:3]==q[:3] and p[4:]==q[4:] and abs(p[3]-q[3]-to+y)<1.e-6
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
    assert vias==13 and len(b.GetTracks())-vias==618
    assert record['pcb']==sha(path) and not record['release']
    audit=dict(pcb_hash=sha(path),planes=planes,source_hash=ref['pcb_hash'],edge_circles=sorted(centers),
        subject_count=len(parts),pads=sum(len(r['pads'])for r in parts.values()),changed=sorted(changed),
        moved_y_mm={r:parts[r]['origin'][1]for r in sorted(changed)},tracks=len(b.GetTracks())-vias,vias=vias,
        checks=record['checks'],release=False,hardware_verified=False,
        inputs={p.name:sha(p)for p in [Path(__file__),Path(__file__).with_name('survey.py'),
                    Path(__file__).with_name('vent_cut.py'),E/'main-geometry.json']})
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
    print('vent_survey.py',audit['pcb_hash'],audit['changed'],audit['pads'],audit['edge_circles'],flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),'--check'in sys.argv)
