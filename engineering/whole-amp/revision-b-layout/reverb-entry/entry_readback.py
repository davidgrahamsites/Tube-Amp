"""Read positions from the corrected Reverb drawing and compare all pads with the source."""
from pathlib import Path
from collections import Counter
import sys
import pcbnew as k
from entry import E,L,NAME,ROOT,PRE,HOLD,sha,read,HERE
import json
IDENTITY=E/'project.json'
NATIVE=ROOT/NAME


def check():
    assert sha(NATIVE)==read(IDENTITY)['readback']['board_hash']
    return sha(NATIVE)


def manifest(*files):
    return dict(pcb_hash=check(),inputs={str(f.relative_to(L)):sha(f)for f in files},**HOLD)


def save(path,data,check_only,*_):
    f=E/path
    result=json.dumps(data,indent=1,sort_keys=True,allow_nan=False)+'\n'
    if not check_only:f.write_text(result)
    assert f.read_text()==result
    print('entry_readback.py',path,data.get('all_pads'),data.get('change_from_first_mm'),sha(f),flush=True)


def inspect():
    target=check()
    prior=L/'evidence/reverb-geometry.json'
    geo=read(prior)
    proposal=read(IDENTITY)
    assert geo['pcb_hash']==sha(PRE)
    pcb=k.LoadBoard(str(NATIVE))
    assert pcb.GetCopperLayerCount()==4 and k.GetBuildVersion()=='10.0.6'
    footprints={f.GetReference():f for f in pcb.GetFootprints()}
    assert len(footprints)==len(pcb.GetFootprints())==94 and set(footprints)==set(geo['parts'])
    shift={}
    total=0
    opens={}
    def net(ref,q):
        raw=q.GetNetname()
        if not raw.startswith('unconnected-('):return raw
        unit='U630A'if (ref,q.GetNumber())==('U630','15')else ref
        assert raw.startswith('unconnected-('+unit+'-') and raw.endswith('-Pad'+q.GetNumber()+')')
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
    assert len(opens)==8 and total==250 and shift==dict(JR1=[0.,1.5],C601=[0.,-1.3]),(total,shift)
    planes=[]
    for z in pcb.Zones():
        if z.GetIsRuleArea():continue
        assert z.GetFilledArea()>0
        planes.append(dict(layer=pcb.GetLayerName(z.GetLayer()),name=z.GetNetname(),filled_mm2=round(z.GetFilledArea()*1e-12,4)))
    via=sum(isinstance(t,k.PCB_VIA)for t in pcb.GetTracks())
    assert (via,len(pcb.GetTracks())-via)==(41,526)and len(planes)==1
    audit=dict(**manifest(prior,Path(__file__)),vias=via,tracks=len(pcb.GetTracks())-via,source=sha(Path(__file__)),parts=94,
         explicit_no_connect=opens,all_pads=total,change_from_first_mm=shift,planes=sorted(planes,key=lambda v:v['layer']))
    geo.update(unchanged_rows_from=geo['pcb_hash'],pcb_hash=target,audit_hash=sha(IDENTITY))
    return {'reverb-audit.json':audit,'reverb-geometry.json':geo}


if __name__=='__main__':
    assert __debug__
    for key,value in inspect().items():save(key,value,'--check'in sys.argv,False)
