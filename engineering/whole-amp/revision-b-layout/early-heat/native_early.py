"""Read the reviewed board and extract revised thermal-contact dimensions with KiCad 10."""
from pathlib import Path
import sys
import pcbnew as k
from early_heat import CAN,SITE,E,NATIVE,HOLD,read,sha,check,save


def measure():
    target=check()
    doc=read(CAN/'evidence/power-geometry.json')
    identity=read(SITE/'identity.json')
    assert identity['source']==doc['pcb_hash'] and identity['candidate']==target
    b=k.LoadBoard(str(NATIVE))
    assert b.GetCopperLayerCount()==8 and k.GetBuildVersion()=='10.0.6'
    by={p.GetReference():p for p in b.GetFootprints()}
    assert len(by)==215 and set(by)-set(doc['parts'])=={'R550','R551','R552'}
    for ref,f in by.items():
        x,y=k.ToMM(f.GetPosition())
        a=f.GetOrientationDegrees()
        if ref not in identity['changes']:
            r=doc['parts'][ref]
            assert abs(x-r['origin'][0])+abs(y-r['origin'][1])+abs((a-r['origin'][2]+180)%360-180)<.00002
            continue
        box=f.GetBoundingBox(False,False)
        pads=[]
        for pad in f.Pads():
            i,=[row for row in identity['changes'][ref] if row['pin']==pad.GetNumber()]
            px,py=k.ToMM(pad.GetPosition())
            assert abs(px-i['x_mm'])+abs(py-i['y_mm'])<1.e-5
            assert pad.GetNetname()==i['net'] and list(k.ToMM(pad.GetSize()))==i['size_mm']
            sx,sy=k.ToMM(pad.GetDrillSize())
            assert sx==sy==i['hole_mm']
            radius=0. if ref=='R17' and pad.GetNumber()=='1' else i['size_mm'][0]/2
            pads.append([pad.GetNumber(),pad.GetNetname(),px,py,*i['size_mm'],radius,sx,sy,1])
        doc['parts'][ref]=dict(origin=[x,y,a],box=list(k.ToMM(box.GetOrigin()))+list(k.ToMM(box.GetEnd())),
            pads=pads,model=False,sheet=f.GetSheetname())
    planes=[]
    for zone in b.Zones():
        if zone.GetIsRuleArea():continue
        assert zone.GetFilledArea()>0
        planes.append(dict(layer=b.GetLayerName(zone.GetLayer()),name=zone.GetNetname(),
            filled_mm2=round(zone.GetFilledArea()*1e-12,4)))
    via=sum(isinstance(t,k.PCB_VIA) for t in b.GetTracks())
    assert (via,len(b.GetTracks())-via)==(identity['vias'],identity['tracks'])==(78,1050)
    audit=dict(vias=via,tracks=identity['tracks'],pcb_hash=target,source=sha(Path(__file__)),parts=len(by),
          planes=sorted(planes,key=lambda v:v['layer']),**HOLD)
    doc.update(unchanged_rows_from=doc['pcb_hash'],pcb_hash=target,audit_hash=sha(SITE/'identity.json'),
        contours_from='Use both cutouts from the native Edge.Cuts layer when sampling material.')
    return {'power-audit.json':audit,'power-geometry.json':doc}


if __name__=='__main__':
    assert __debug__
    for key,value in measure().items():save(key,value,'--check'in sys.argv,False)
