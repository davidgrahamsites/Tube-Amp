"""Read back the saved T05-G study with KiCad. Check the drawing, placement and routing plan."""
from pathlib import Path
from collections import Counter
import json,re,sys
from intent_g import NAME,HERE,digest,read
from native_g import k,native,place,stack,SEQUENCE
from board_model_g import Layout,pads,box,xy,W,H
from package import thermal_grid
from math import hypot

PCB=NAME+'.kicad_pcb'
HARDWARE=('H1','H2','H3','H4')
RESERVOIR=('C21','C24','C27','C28')


def rounded(a):
    return round(a,5)


def mm(n):
    return rounded(k.ToMM(n))


def at(q):
    return rounded(k.ToMM(q.x)-place.OX),rounded(k.ToMM(q.y)-place.OY)


def width_height(p):
    w,h=map(rounded,k.ToMM(p.GetSize()))
    if round(p.GetOrientationDegrees())%180:w,h=h,w
    return w,h


def land(p):
    return (p.GetNumber(),*at(p.GetPosition()),*width_height(p),mm(p.GetDrillSize().x),mm(p.GetDrillSize().y))


def placement(folder,board,data):
    comp,links,names=native.physical(folder)
    layout=Layout(folder)
    pos=data['positions']
    by_id={fp.GetReference():fp for fp in board.GetFootprints()}
    assert len(board.GetFootprints())==288 and set(by_id)==set(comp)==set(pos)==set(layout.rows)
    printed=read(folder/'legends.json')
    count=Counter()
    repeats={}
    for r,fp in sorted(by_id.items()):
        c=comp[r]
        x,y,ang,*side=pos[r]
        assert fp.GetValue()==c.findtext('value'),r
        assert fp.GetFPIDAsString()==c.findtext('footprint')==layout.rows[r]['footprint'],r
        assert at(fp.GetPosition())==(rounded(x),rounded(y)),r
        assert round(fp.GetOrientationDegrees()-ang,5)%360==0,r
        assert fp.IsFlipped()==bool(side and side[0]=='B'),r
        count['back'if fp.IsFlipped()else'front']+=1
        assert fp.Reference().IsVisible()==bool(printed['refs'][r]),r
        count['silk']+=int(fp.Reference().IsVisible())
        path=c.find('sheetpath').get('tstamps').strip('/').split('/')+[c.findtext('tstamps').split()[0]]
        ids=fp.GetPath()
        assert [str(ids[i].AsString())for i in range(len(ids))]==[s for s in path if s],r
        assert fp.GetSheetfile()==dict((p.get('name'),p.get('value'))for p in c.findall('property')).get('Sheetfile','')
        expected=sorted((n,*map(rounded,(x,y,w,h,dx,dy)))for n,x,y,w,h,rad,dx,dy in pads(pos[r],layout.shapes[r]))
        found=[]
        seen=Counter()
        for p in fp.Pads():
            n=p.GetNumber()
            if not n and r not in HARDWARE:
                assert not p.IsOnLayer(k.F_Cu)and not p.IsOnLayer(k.B_Cu)and not p.GetDrillSize().x,r
                count['aperture_only']+=1
                continue
            found.append(land(p))
            if not n:
                assert p.GetAttribute()==k.PAD_ATTRIB_NPTH and land(p)[-2:]==(3.2,3.2),r
                count['mounts']+=1
                continue
            net,fn,typ=links[r][n]
            assert (p.GetNetname(),p.GetPinFunction(),p.GetPinType())==(net,fn,typ),(r,n,net,fn,typ,p.GetPinType())
            assert p.IsOnLayer(fp.GetLayer()),(r,n)
            seen[n]+=1
        assert sorted(found)==expected,(r,sorted(found),expected)
        assert set(seen)==set(links[r])
        count['pads']+=sum(seen.values())
        count['pins']+=len(seen)
        for n,t in seen.items():
            if t>1:repeats[r+'.'+n]=t
    assert repeats=={n:2 for n in ('U5.1','U5.4','U5.7','U5.10','U10.2')},repeats
    assert count['pins']==793 and count['pads']==798 and count['mounts']==4
    assert count['back']==114 and count['front']==174
    return dict(count),repeats,names


def segment(signal,layer,w,a,b):
    return (signal,layer,rounded(w),*sorted((tuple(map(rounded,a)),tuple(map(rounded,b)))))


def copper(board,data,names):
    expected=Counter(segment(n,i,w,a,b)for n,i,w,a,b in data['tracks'])
    holes=Counter((n,*map(rounded,(x,y,d,h)))for n,x,y,d,h in data['vias'])
    have=Counter()
    tracks=Counter()
    barrel=Counter()
    for t in board.GetTracks():
        net=t.GetNetname().split('/')[-1]
        assert t.GetNetname()==names[net],net
        if isinstance(t,k.PCB_VIA):
            assert t.GetViaType()==k.VIATYPE_THROUGH
            assert t.TopLayer()==k.F_Cu and t.BottomLayer()==k.B_Cu
            h=mm(t.GetDrillValue())
            barrel[h]+=1
            have[(net,*at(t.GetPosition()),mm(t.GetWidth()),h)]+=1
        else:
            key=segment(net,SEQUENCE.index(t.GetLayer()),mm(t.GetWidth()),at(t.GetStart()),at(t.GetEnd()))
            tracks[key]+=1
    assert tracks==expected,(list((tracks-expected).items())[:2],list((expected-tracks).items())[:2])
    assert have==holes,(list((have-holes).items())[:2],list((holes-have).items())[:2])
    assert sum(have.values())==500 and sum(tracks.values())==1857
    u2=data['positions']['U2']
    grid=thermal_grid()
    assert len(grid)==32
    for x,y,d,h in grid:
        assert have[('GND',*map(rounded,xy(u2,x,y)),d,h)]==1
    window=min(abs(y)-4.36/2-d/2 for x,y,d,h in grid)
    assert window>.16
    zones={}
    for z in board.Zones():
        layer=SEQUENCE.index(z.GetLayer())
        signal=z.GetNetname().split('/')[-1]
        assert z.IsFilled() and z.GetFilledPolysList(z.GetLayer()).OutlineCount()>0
        assert (layer,signal)in ((1,'GND'),(3,'V3'),(3,'VA'),(4,'VP'),(6,'GND'))
        assert mm(z.GetMinThickness())==(.425 if signal=='GND'else .35)
        assert mm(z.GetLocalClearance())==(.265 if signal=='GND'else .25)
        zones[f'{layer}.{signal}']=z.GetFilledPolysList(z.GetLayer()).OutlineCount()
    assert len(zones)==len(board.Zones())==5
    return dict(tracks=sum(tracks.values()),vias=sum(have.values()),drills_mm=dict(sorted((str(h),v)for h,v in barrel.items())),
        planes=zones,heat_vias=len(grid),paste_to_via_land_mm=round(window,5))


def mechanical(folder,board,data):
    p=place.edge()
    edges=[]
    silk=Counter()
    for d in board.GetDrawings():
        if d.GetLayer()==k.Edge_Cuts:
            edges.append((at(d.GetStart()),at(d.GetEnd())))
        if isinstance(d,k.PCB_TEXT)and d.GetLayer()in (k.F_SilkS,k.B_SilkS):
            silk[d.GetText(),'F' if d.GetLayer()==k.F_SilkS else 'B']+=1
    path=[(x-place.OX,y-place.OY)for x,y in p]
    assert Counter(edges)==Counter(zip(path,path[1:]+path[:1]))
    assert silk==Counter((s,face)for s,face,hit in read(folder/'legends.json')['marks']if hit),silk
    assert all(silk[t,side]for side in ('F','B')for t in ('FLOATING','NO GND','HOLD','NO POWER'))
    design=Layout(folder)
    poses=data['positions']
    bounds={}
    for r in RESERVOIR:
        seat=poses[r]
        s=design.shapes[r]
        copper=list(pads(seat,s))
        assert [a[0]for a in copper]==['1','2'] and all(a[-2:]==(.8,.8) for a in copper)
        assert abs(hypot(copper[0][1]-copper[1][1],copper[0][2]-copper[1][2])-3.5)<.00001
        x,y=xy(seat,1.75,0)
        gaps=[(min(x,y,W-x,H-y)-4.25,'edge')]
        for q,pt in poses.items():
            if r==q or (len(pt)>3 and pt[3]=='B'):continue
            a,b,c,d=box(pt,design.shapes[q])
            if q in RESERVOIR:
                u,v=xy(pt,1.75,0)
                gap=hypot(u-x,v-y)-8.5
            else:gap=hypot(max(a-x,x-c,0),max(b-y,y-d,0))-4.25
            gaps.append((gap,q))
        gap,near=min(gaps)
        assert gap>=0,(r,near,gap)
        bounds[r]=dict(center_mm=[x,y],plan_gap_mm=rounded(gap),neighbor=near)
    return dict(outline_mm=[W,H],chamfer_mm=2,edge_count=len(edges),silk_marks=sum(silk.values()),
        centers=bounds,case_max_mm=[8.5,13],nominal_pitch_mm=3.5,lead_mm=.6,hole_mm=.8,
        radial_room_mm=.1,fit_verified=False)


def measure(folder):
    report=read(folder/'drc.json')
    assert not any(report[k]for k in ('unconnected_items','schematic_parity','violations','ignored_checks'))
    assert set(report['included_severities'])=={'error','warning','exclusion'}
    data=read(folder/'fine.json')
    assert not any(data[k]for k in ('fan_close','routed_close','routed_misses','fan_misses'))
    path=folder/PCB
    initial=digest(path)
    board=k.LoadBoard(str(path))
    assert board.GetCopperLayerCount()==8
    st=re.findall(r'\(layer "([^"]+)"\s+\(type "([^"]+)"\)\s+\(thickness ([\d.]+)\)',path.read_text())
    nominal=[(n,t,float(v))for n,t,v in st if t in ('copper','prepreg','core')]
    assert nominal==stack.parameters(8),nominal
    count,twins,names=placement(folder,board,data)
    traces=copper(board,data,names)
    mech=mechanical(folder,board,data)
    assert initial==digest(path)
    return dict(board_sha256=initial,stack_mm=nominal,positions=count,duplicate_lands=twins,copper=traces,
        mechanical=mech,hold=True,release=False,operation_authorized=False,hardware_verified=False)


if __name__=='__main__':
    assert __debug__
    folder=Path(sys.argv[1]).resolve()
    assert folder.name=='carrier-g' and HERE.parents[3]not in folder.parents
    result=measure(folder)
    dest=folder/'geometry.json'
    if '--check' in sys.argv:assert read(dest)==json.loads(json.dumps(result))
    else:dest.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print('verify_board_g.py',result['positions'],result['copper'],result['mechanical']['centers'])
