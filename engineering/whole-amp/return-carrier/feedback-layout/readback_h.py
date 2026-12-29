"""Read back every placed land, pin assignment, track and via in the held eight-layer drawing."""
from collections import Counter
from pathlib import Path
from math import hypot
from unittest.mock import patch
import re,sys
import plan_h as spec
from plan_h import read,save,sha,PCB,NETWORK,TAG,BLOCK
from native_h import k,native,SEQUENCE,stack,components
import verify_board_g as parent
from verify_board_g import segment,mm,rounded,at,land
from board_model_g import pads,box


def layout(folder,board,data):
    book=spec.shapes(folder)
    refs,links,names=native.physical(folder)
    poses=data['positions']
    printed=read(folder/'legends.json')
    rows={fp.GetReference():fp for fp in board.GetFootprints()}
    assert len(board.GetFootprints())==291 and set(rows)==set(refs)==set(poses)==set(book.rows)
    counts=Counter()
    duplicates={}
    records={}
    for ref,item in rows.items():
        c=refs[ref]
        pose=poses[ref]
        x,y,angle,*side=pose
        on_back=(side==['B'])
        assert item.IsFlipped()==on_back and at(item.GetPosition())==(x,y)
        assert round(item.GetOrientationDegrees()-angle,5)%360==0
        assert item.GetValue()==c.findtext('value') and item.GetFPIDAsString()==c.findtext('footprint')
        path=c.find('sheetpath').get('tstamps').strip('/').split('/')+[c.findtext('tstamps').split()[0]]
        ids=item.GetPath()
        assert [str(ids[i].AsString())for i in range(len(ids))]==[s for s in path if s]
        assert item.GetSheetfile()==dict((p.get('name'),p.get('value'))for p in c.findall('property')).get('Sheetfile','')
        assert item.Reference().IsVisible()==bool(printed['refs'][ref])
        specrow=book.rows[ref]
        if ref in NETWORK:
            for prop in specrow['fields']:
                assert item.GetField(prop).GetText()==specrow['fields'][prop]
        counts['rear'if on_back else 'front']+=1
        copper=list(pads(pose,book.shapes[ref]))
        expected=sorted((n,*map(rounded,(x,y,w,h,dx,dy)))for n,x,y,w,h,_,dx,dy in copper)
        found=[]
        numbered=Counter()
        for pad in item.Pads():
            n=pad.GetNumber()
            if not n and ref not in parent.HARDWARE:
                assert not pad.IsOnLayer(k.F_Cu)and not pad.IsOnLayer(k.B_Cu)and not pad.GetDrillSize().x
                continue
            found.append(land(pad))
            if not n:
                assert pad.GetAttribute()==k.PAD_ATTRIB_NPTH and land(pad)[-2:]==(3.2,3.2)
                counts['mounts']+=1
                continue
            assert (pad.GetNetname(),pad.GetPinFunction(),pad.GetPinType())==links[ref][n],(ref,n)
            assert pad.IsOnLayer(item.GetLayer())
            numbered[n]+=1
        assert sorted(found)==expected and set(numbered)==set(links[ref]),ref
        counts['pins']+=len(numbered)
        counts['pads']+=sum(numbered.values())
        duplicates.update({ref+'.'+n:v for n,v in numbered.items()if v>1})
        records[ref]=dict(pose=pose,name=specrow['value'],area=box(pose,book.shapes[ref]),
            pins=specrow['pins'],pads=copper,part=specrow['fields']['Trial part'],
            code=specrow['fields']['China code'],type=specrow['footprint'].split(':')[-1],
            silk=bool(printed['refs'][ref]),source=specrow['fields'].get('Source ref',''))
    assert duplicates=={r:2 for r in ('U5.1','U5.4','U5.7','U5.10','U10.2')}
    assert counts==dict(front=175,rear=116,pins=799,pads=804,mounts=4)
    return names,dict(counts),records


def conductive(board,data,names):
    expected=Counter(segment(*row)for row in data['tracks'])
    holes=Counter((n,*map(rounded,(x,y,d,h)))for n,x,y,d,h in data['vias'])
    assert len(holes)==501 and len(expected)==len(data['tracks'])
    seen=Counter()
    used=Counter()
    for item in board.GetTracks():
        full=item.GetNetname()
        net=full.split('/')[-1]
        assert names[net]==full
        if isinstance(item,k.PCB_VIA):
            assert item.TopLayer()==k.F_Cu and item.BottomLayer()==k.B_Cu
            assert item.GetViaType()==k.VIATYPE_THROUGH
            widths={mm(item.GetWidth(z))for z in SEQUENCE}
            assert len(widths)==1
            seen[(net,*at(item.GetPosition()),widths.pop(),mm(item.GetDrillValue()))]+=1
        else:
            used[segment(net,SEQUENCE.index(item.GetLayer()),mm(item.GetWidth()),
                         at(item.GetStart()),at(item.GetEnd()))]+=1
    assert holes==seen and expected==used
    planes=[]
    for z in board.Zones():
        layer=z.GetLayer()
        shape=z.GetFilledPolysList(layer)
        assert z.IsFilled()and shape.OutlineCount()==1 and shape.HoleCount(0)==0
        path=shape.Outline(0)
        poly=[]
        for i in range(path.PointCount()):
            pt=path.CPoint(i)
            poly.extend([round((pt.x-90000000)/1000),round((pt.y-65000000)/1000)])
        planes.append([z.GetNetname().split('/')[-1],board.GetLayerName(layer),poly])
    assert sorted(p[:2]for p in planes)==[['GND','In1.Cu'],['GND','In6.Cu'],['V3','In3.Cu'],['VA','In3.Cu'],['VP','In4.Cu']]
    return sorted(planes)


def measure(folder,check):
    report=read(folder/'drc.json')
    assert set(report['included_severities'])=={'error','warning','exclusion'}
    assert not any(report[k]for k in ('unconnected_items','schematic_parity','violations','ignored_checks'))
    des=components(folder,True)
    path=folder/PCB
    key=sha(path)
    board=k.LoadBoard(str(path))
    assert board.GetCopperLayerCount()==8 and board.GetTitleBlock().GetRevision()==TAG
    st=re.findall(r'\(layer "([^"]+)"\s+\(type "([^"]+)"\)\s+\(thickness ([\d.]+)\)',path.read_text())
    assert [(n,t,float(v))for n,t,v in st if t in ('copper','prepreg','core')]==stack.parameters(8)
    names,count,records=layout(folder,board,des)
    planes=conductive(board,des,names)
    with patch.object(parent,'Layout',spec.shapes):
        mech=parent.mechanical(folder,board,des)
    marks=read(folder/'legends.json')['marks']
    assert sum(1 for n,s,p in marks if p and TAG in n)==2
    lengths=Counter()
    for n,z,w,(x,y),(a,b) in des['added']:
        lengths[n+' '+board.GetLayerName(SEQUENCE[z])]+=hypot(a-x,b-y)
    obj=dict(board_sha256=key,positions=count,tracks=len(des['tracks']),via_count=len(des['vias']),
        changed=des['added'],removed=des['removed'],lengths_mm=dict(lengths),via=spec.VIA,
        planes=[p[:2]for p in planes],mechanical=mech,**BLOCK)
    assert key==sha(path)
    save(folder/'geometry.json',obj,check)
    view=dict(hash=key,revision=TAG,parts=records,tracks=des['tracks'],vias=des['vias'],planes=planes,
              layerNames=[board.GetLayerName(z)for z in SEQUENCE],marks=marks)
    import json
    script='window.GBoard='+json.dumps(view,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))+';\n'
    dest=folder/'copper.js'
    if check:assert dest.read_text()==script
    else:dest.write_text(script)
    print('readback_h.py',key[:12],count,len(des['tracks']),len(des['vias']),dict(lengths))


if __name__=='__main__':
    assert __debug__
    measure(Path(sys.argv[1]).resolve(),'--check'in sys.argv)
