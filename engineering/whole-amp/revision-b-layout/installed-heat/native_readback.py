"""Read all three native drawings with KiCad. Compare each moved pad to the approved displacement."""
from pathlib import Path
import sys,csv,hashlib,json,re
from collections import Counter
import pcbnew as pcb
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
L=HERE.parent
MATED=L/'mated-review'
SIGNED=E/'project.json'
AUDIT=L/'power-fit/evidence/identity.json'
POWER=L/'power-fit/evidence/pads.csv'
SOURCE={'power':L/'board-heat/evidence','main':L/'lid-room/evidence','reverb':L/'reverb-entry/evidence'}
COUNT={'power':(215,574,546,24,1076,79,5,8),'main':(140,374,338,17,671,13,6,6),'reverb':(94,250,245,8,526,41,1,4)}
HOLD=dict(hardware_verified=False,release=False,operation_authorized=False)
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def assignments(tag,pins,base):
    moved={}
    if tag=='main':
        for ref,(dx,dy)in pins['moves_from_access'].items():
            part=base[ref]
            x,y,t=part['origin']
            moved[ref]=[round(x+dx,6),round(y+dy,6),t]
            for pad in part['pads']:
                pad[2]=round(pad[2]+dx,6)
                pad[3]=round(pad[3]+dy,6)
        assert len(moved)==4
    if tag=='power':
        record=read(AUDIT)
        assert record['candidate']==pins['boards'][tag]['board_hash']
        for ref,(before,after)in record['moves'].items():
            assert before==base[ref]['origin']
            moved[ref]=after
        with POWER.open()as doc:
            rows=list(csv.DictReader(doc))
        assert len(rows)==34 and sum(r['Pin']!='slot'for r in rows)==33 and {v['Reference']for v in rows}==set(moved)
        for row in rows:
            ref=row['Reference']
            number=row['Pin']
            old=[float(row['Old '+a+' mm'])for a in 'XY']
            new=[float(row['New '+a+' mm'])for a in 'XY']
            signal=row['Net']
            if signal.startswith('unconnected-('):
                assert signal==record['no_connects'][ref+'.'+number]
                signal=''
            pad,=[q for q in base[ref]['pads']if q[:2]==[''if number=='slot'else number,signal]and q[2:4]==old]
            pad[2:4]=new
    return moved


def rotate(q,size):
    angle=q.GetOrientationDegrees()%360
    a,b=pcb.ToMM(size)
    assert angle in (0,90,180,270)or a==b
    return (b,a)if angle%180 else (a,b)


def inspect(tag,doc):
    info=doc['boards'][tag]
    source=SOURCE[tag]/(tag+'-geometry.json')
    old=read(source)
    original=SOURCE[tag]/(tag+'-audit.json')
    assert old['pcb_hash']==read(original)['pcb_hash']
    native,=(MATED/tag).glob('*.kicad_pcb')
    assert sha(native)==info['board_hash']
    board=pcb.LoadBoard(str(native))
    assert pcb.GetBuildVersion()=='10.0.6'
    items={p.GetReference():p for p in board.GetFootprints()}
    assert len(items)==len(board.GetFootprints())and set(items)==set(old['parts'])
    moves=assignments(tag,doc,old['parts'])
    nc={}
    def net(ref,p):
        raw=p.GetNetname()
        if not raw.startswith('unconnected-('):return raw
        assert raw not in nc and raw.endswith('-Pad'+p.GetNumber()+')')
        nc[raw]=[ref,p.GetNumber()]
        return ''
    def xy(v):return tuple(round(x,5)for x in v)
    total=numbered=0
    for k,f in items.items():
        g=old['parts'][k]
        x,y,t=moves.get(k,g['origin'])
        assert xy([x,y])==xy(pcb.ToMM(f.GetPosition()))and abs((t-f.GetOrientationDegrees()+180)%360-180)<1.e-5,k
        if k in moves:
            b=f.GetBoundingBox(False,False)
            g.update(origin=[x,y,t],box=[*pcb.ToMM(b.GetOrigin()),*pcb.ToMM(b.GetEnd())])
        expected=Counter((p[0],p[1],*xy(p[2:4]),*xy(p[4:6]),*xy(p[7:9]))for p in g['pads'])
        actual=Counter((p.GetNumber(),net(k,p),*xy(pcb.ToMM(p.GetPosition())),*xy(rotate(p,p.GetSize())),
            *xy(rotate(p,p.GetDrillSize())))for p in f.Pads()if p.IsOnLayer(pcb.F_Cu)or p.IsOnLayer(pcb.B_Cu)or p.GetDrillSize().x)
        assert expected==actual,(k,expected-actual,actual-expected)
        total+=sum(actual.values())
        numbered+=sum(n for row,n in actual.items()if row[0])
    tracks=board.GetTracks()
    vias=sum(isinstance(q,pcb.PCB_VIA)for q in tracks)
    assert not any(q.GetNetname()in nc for q in tracks)
    planes=[]
    for z in board.Zones():
        if z.GetIsRuleArea():continue
        assert z.GetFilledArea()>0
        planes.append(dict(layer=board.GetLayerName(z.GetLayer()),name=z.GetNetname(),filled_mm2=round(z.GetFilledArea()*1.e-12,4)))
    allcounts=(len(items),total,numbered,len(nc),len(tracks)-vias,vias,len(planes),board.GetCopperLayerCount())
    assert allcounts==COUNT[tag],allcounts
    assert nc==read(original)['explicit_no_connect']
    evidence=[source,original,SIGNED,Path(__file__),POWER,AUDIT]
    row=dict(pcb_hash=sha(native),inputs={str(x.relative_to(L)):sha(x)for x in evidence},parts=len(items),
        all_pads=total,numbered_pads=numbered,explicit_no_connect=nc,tracks=len(tracks)-vias,vias=vias,
        revised_positions=moves,planes=sorted(planes,key=lambda p:(p['layer'],p['name'])),**HOLD)
    old.update(unchanged_rows_from=old['pcb_hash'],pcb_hash=sha(native),audit_hash=sha(SIGNED),**HOLD)
    print('native_readback.py',tag,allcounts,flush=True)
    return {tag+'-audit':row,tag+'-geometry':old}


if __name__=='__main__':
    assert __debug__
    record=read(SIGNED)
    assert not any(record[k]for k in HOLD)
    assert all(sha(MATED/k)==v for k,v in record['candidate'].items())
    reports={}
    for key in SOURCE:reports.update(inspect(key,record))
    for name,body in reports.items():
        raw=json.dumps(body,sort_keys=True,allow_nan=False,indent=1)+'\n'
        path=E/(name+'.json')
        if '--check'not in sys.argv:path.write_text(raw)
        assert raw==path.read_text()
