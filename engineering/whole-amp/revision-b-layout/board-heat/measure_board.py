"""Compare all Power pad coordinates to the first alternate path. Read only the signed native file."""
from pathlib import Path
from collections import Counter
import sys
import pcbnew as k
from binding import E,REF,OUT,NATIVE,IDENTITY,HOLD,check,sha,read,save,manifest


def inspect():
    target=check()
    prior=REF/'evidence/power-geometry.json'
    geo=read(prior)
    proposal=read(IDENTITY)
    assert geo['pcb_hash']==sha(REF.parent/'early-review/power/PowerControl_B.kicad_pcb')
    pcb=k.LoadBoard(str(NATIVE))
    assert pcb.GetCopperLayerCount()==8 and k.GetBuildVersion()=='10.0.6'
    footprints={f.GetReference():f for f in pcb.GetFootprints()}
    assert len(footprints)==len(pcb.GetFootprints())==215 and set(footprints)==set(geo['parts'])
    shift={}
    total=0
    opens={}
    def net(ref,q):
        raw=q.GetNetname()
        if not raw.startswith('unconnected-('):return raw
        assert raw.startswith('unconnected-('+ref+'-') and raw.endswith('-Pad'+q.GetNumber()+')')
        assert raw not in opens
        opens[raw]=[ref,q.GetNumber()]
        return ''
    project=lambda a,b:(round(a,5),round(b,5))
    for ref,f in footprints.items():
        g=geo['parts'][ref]
        a,b,rot=g['origin']
        x,y=k.ToMM(f.GetPosition())
        assert abs((rot-f.GetOrientationDegrees()+180)%360-180)<1.e-5
        dx,dy=project(x-a,y-b)
        if dx or dy:
            shift[ref]=[dx,dy]
            box=f.GetBoundingBox(False,False)
            g.update(origin=[x,y,rot],box=list(k.ToMM(box.GetOrigin()))+list(k.ToMM(box.GetEnd())))
            for pad in g['pads']:pad[2:4]=project(pad[2]+dx,pad[3]+dy)
        old=Counter((q[0],q[1],*project(*q[2:4]))for q in g['pads'])
        new=Counter((q.GetNumber(),net(ref,q),*project(*k.ToMM(q.GetPosition())))for q in f.Pads()
             if q.IsOnLayer(k.F_Cu)or q.IsOnLayer(k.B_Cu)or q.GetDrillSize().x)
        assert old==new,(ref,list((old-new).items())[:1],list((new-old).items())[:1])
        total+=sum(new.values())
    assert not any(t.GetNetname()in opens for t in pcb.GetTracks())
    assert total==574 and shift==dict(H4=[0.,.55],R550=[0.,-.06],R551=[-.35,-.06],R552=[.05,-.06]),shift
    planes=[]
    for z in pcb.Zones():
        if z.GetIsRuleArea():continue
        assert z.GetFilledArea()>0
        planes.append(dict(layer=pcb.GetLayerName(z.GetLayer()),name=z.GetNetname(),filled_mm2=round(z.GetFilledArea()*1e-12,4)))
    via=sum(isinstance(t,k.PCB_VIA)for t in pcb.GetTracks())
    assert (via,len(pcb.GetTracks())-via)==(proposal['vias'],proposal['tracks'])and len(planes)==5
    audit=dict(**manifest(prior,Path(__file__)),vias=via,tracks=proposal['tracks'],source=sha(Path(__file__)),parts=215,
         explicit_no_connect=opens,all_pads=total,change_from_first_mm=shift,planes=sorted(planes,key=lambda v:v['layer']))
    geo.update(unchanged_rows_from=geo['pcb_hash'],pcb_hash=target,audit_hash=sha(IDENTITY))
    return {'power-audit.json':audit,'power-geometry.json':geo}


if __name__=='__main__':
    assert __debug__
    for key,value in inspect().items():save(key,value,'--check'in sys.argv,False)
