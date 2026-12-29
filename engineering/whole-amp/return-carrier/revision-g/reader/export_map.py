"""Read the checked T05-G zones and pad locations. Run with KiCad Python."""
from pathlib import Path
import sys,json,hashlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
import pcbnew as k
from board_model_g import READ,pads,box,Layout

def extract():
    e=ROOT/'evidence'
    pcb=ROOT/'board/T05_Return.kicad_pcb'
    digest=hashlib.sha256(pcb.read_bytes()).hexdigest()
    assert digest==READ(e/'geometry.json')['board_sha256']
    receipt=READ(e/'seal.json')
    for name in ('fit.json','fine.json','identity.json','legends.json'):
        assert receipt['evidence'][name]==hashlib.sha256((e/name).read_bytes()).hexdigest()
    table=Layout(e)
    data=READ(e/'fine.json')
    ids=READ(e/'identity.json')
    labels=READ(e/'legends.json')
    book={}
    for ref,q in ids['components'].items():
        pose=data['positions'][ref]
        actual=table.shapes[ref]
        book[ref]=dict(pose=pose,name=q['value'],type=q['footprint'].split(':')[-1],area=box(pose,actual),
            pins=q['pins'],pads=list(pads(pose,actual)),part=q['fields']['Trial part'],code=q['fields']['China code'],
            source=q['fields'].get('Source ref',''),silk=bool(labels['refs'][ref]))
    board=k.LoadBoard(str(pcb))
    planes=[]
    for z in board.Zones():
        poly=z.GetFilledPolysList(z.GetLayer())
        assert z.IsFilled() and poly.OutlineCount()==1 and poly.HoleCount(0)==0
        path=poly.Outline(0)
        vertices=[]
        for i in range(path.PointCount()):
            p=path.CPoint(i)
            vertices.extend([round((p.x-90000000)/1000),round((p.y-65000000)/1000)])
        planes.append([z.GetNetname().split('/')[-1],board.GetLayerName(z.GetLayer()),vertices])
    assert len(planes)==5
    assert len(book)==288 and sum(len(q['pins'])for q in book.values())==793
    return dict(revision='T05-G',hash=digest,parts=book,tracks=data['tracks'],vias=data['vias'],
        planes=sorted(planes),layerNames=[board.GetLayerName(i)for i in (k.F_Cu,k.In1_Cu,k.In2_Cu,
        k.In3_Cu,k.In4_Cu,k.In5_Cu,k.In6_Cu,k.B_Cu)],marks=labels['marks'])


if __name__=='__main__':
    assert __debug__
    out=HERE/'evidence/copper.js'
    obj=extract()
    body='window.GBoard='+json.dumps(obj,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':'))+';\n'
    if '--check'in sys.argv:assert out.read_text()==body
    else:out.write_text(body)
    print('export_map.py',len(obj['parts']),'positions',sum(len(p[2])//2 for p in obj['planes']),'vertices',len(body))
