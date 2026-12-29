"""Read positions from the access trial for Main drawing and compare all pads with the source."""
from pathlib import Path
from collections import Counter
import sys
import pcbnew as k
import hashlib
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
ROOT=L/'access-review'
NAME=Path('main/Main_B.kicad_pcb')
PRE=L/'boards-review'/NAME
HOLD=dict(release=False,hardware_verified=False,operation_authorized=False)
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
read=lambda f:json.loads(f.read_bytes())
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
    print('main_readback.py',path,data.get('all_pads'),data.get('change_from_first_mm'),sha(f),flush=True)


def inspect():
    target=check()
    prior=L/'evidence/main-wide-geometry.json'
    geo=read(prior)
    proposal=read(IDENTITY)
    assert geo['pcb_hash']==sha(PRE)
    pcb=k.LoadBoard(str(NATIVE))
    assert pcb.GetCopperLayerCount()==6 and k.GetBuildVersion()=='10.0.6'
    footprints={f.GetReference():f for f in pcb.GetFootprints()}
    assert len(footprints)==len(pcb.GetFootprints())==140 and set(footprints)==set(geo['parts'])
    shift={}
    total=0
    opens={}
    def net(ref,q):
        raw=q.GetNetname()
        if not raw.startswith('unconnected-('):return raw
        unit=ref
        assert raw.startswith('unconnected-('+unit+'-') and raw.endswith('-Pad'+q.GetNumber()+')')
        assert raw not in opens
        opens[raw]=[ref,q.GetNumber()]
        return ''
    project=lambda a,b:(round(a,5),round(b,5))
    def rotated(q,size):
        degrees=q.GetOrientationDegrees()%360
        assert degrees in (0,90,180,270)
        dims=k.ToMM(size)
        return dims[::-1]if degrees in (90,270)else dims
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
        if ref in proposal['headers']:
            assert str(f.GetFPID().GetLibItemName()).endswith('_43045-0412_2x02_P3.00mm_Vertical')
            assert len(g['pads'])==5 and g['pads'][0][4]==3.
            g['pads']=g['pads'][1:]
            for offset in (-3.,6.):
                g['pads'].append(['','',*project(x+offset,y+3.94),1.02,1.02,.51,1.02,1.02,1])
        old=Counter((q[0],q[1],*project(*q[2:4]),*q[4:6],*q[7:9])for q in g['pads'])
        new=Counter((q.GetNumber(),net(ref,q),*project(*k.ToMM(q.GetPosition())),*rotated(q,q.GetSize()),*rotated(q,q.GetDrillSize()))for q in f.Pads()
             if q.IsOnLayer(k.F_Cu)or q.IsOnLayer(k.B_Cu)or q.GetDrillSize().x)
        assert old==new,(ref,list((old-new).items())[:1],list((new-old).items())[:1])
        total+=sum(new.values())
    assert not any(t.GetNetname()in opens for t in pcb.GetTracks())
    assert len(opens)==17 and total==374 and shift==proposal['moves_mm'],(total,shift)
    assert sum(bool(p[0])for g in geo['parts'].values()for p in g['pads'])==338
    planes=[]
    for z in pcb.Zones():
        if z.GetIsRuleArea():continue
        assert z.GetFilledArea()>0
        planes.append(dict(layer=pcb.GetLayerName(z.GetLayer()),name=z.GetNetname(),filled_mm2=round(z.GetFilledArea()*1e-12,4)))
    via=sum(isinstance(t,k.PCB_VIA)for t in pcb.GetTracks())
    assert (via,len(pcb.GetTracks())-via)==(13,668)and len(planes)==6
    audit=dict(**manifest(prior,Path(__file__)),vias=via,tracks=len(pcb.GetTracks())-via,source=sha(Path(__file__)),parts=140,numbered_pads=338,
         explicit_no_connect=opens,all_pads=total,change_from_first_mm=shift,planes=sorted(planes,key=lambda v:v['layer']))
    geo.update(unchanged_rows_from=geo['pcb_hash'],pcb_hash=target,audit_hash=sha(IDENTITY))
    return {'main-audit.json':audit,'main-geometry.json':geo}


if __name__=='__main__':
    assert __debug__
    for key,value in inspect().items():save(key,value,'--check'in sys.argv,False)
