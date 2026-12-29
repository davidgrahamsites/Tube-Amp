"""Measure B1 footprints in native KiCad, before any placement. KiCad Python 3.9."""
from pathlib import Path
import sys
import re
import pcbnew as p
from paths import read,E,OLD,dump,footprint,NAMES,CAD

TAGS={'main':'Main','power':'PowerControl','reverb':'Reverb'}


def load_fp(key):
    f=footprint(key)
    fp=p.FootprintLoad(str(f.parent),f.stem)
    if fp is None:raise ValueError(key)
    fp.SetFPIDAsString(key)
    return fp


def size(box):
    return [round(a,5) for a in (*p.ToMM(box.GetOrigin()),*p.ToMM(box.GetEnd()))]


def shape(key):
    fp=load_fp(key)
    pads=[]
    for pad in fp.Pads():
        if not pad.IsOnLayer(p.F_Cu) and not pad.GetDrillSize().x:continue
        no=pad.GetNumber()
        x,y=p.ToMM(pad.GetPosition())
        w,h=p.ToMM(pad.GetSize())
        if round(pad.GetOrientationDegrees())%180:w,h=h,w
        radius=0
        if pad.GetShape() in (p.PAD_SHAPE_CIRCLE,p.PAD_SHAPE_OVAL):radius=min(w,h)/2
        if pad.GetShape()==p.PAD_SHAPE_ROUNDRECT:radius=p.ToMM(pad.GetRoundRectCornerRadius())
        pads.append([no,x,y,w,h,round(radius,6),p.ToMM(pad.GetDrillSize().x),p.ToMM(pad.GetDrillSize().y)])
    fp.BuildCourtyardCaches()
    poly=fp.GetCourtyard(p.F_CrtYd)
    court=size(poly.BBox()) if poly.OutlineCount() else None
    bounds=size(fp.GetBoundingBox(False,False))
    assert all(abs(v)<125 for v in (court or bounds)),(key,court,bounds)
    return dict(pads=pads,court=court,box=bounds,model=bool(fp.Models().size()))


def outline(tag):
    b=p.LoadBoard(str(OLD/'boards'/('Renegade_'+TAGS[tag]+'.kicad_pcb')))
    old={fp.GetReference():[list(p.ToMM(fp.GetPosition())),fp.GetOrientationDegrees(),fp.GetFPIDAsString()]
         for fp in b.GetFootprints()}
    edges=[[list(p.ToMM(g.GetStart())),list(p.ToMM(g.GetEnd()))] for g in b.GetDrawings() if g.GetLayer()==p.Edge_Cuts]
    return old,edges


def measure(target):
    library={}
    for tag in NAMES:
        comp=read(E/(tag+'-source.json'))['positions']
        old,edges=outline(tag)
        pages={}
        for src in (CAD/tag).glob('*.kicad_sch'):
            for r in re.findall(r'^\(symbol \(lib_id .*?\(property "Reference" "([^"]+)"',src.read_text(),re.M):
                if r in comp:pages[r]=int(src.name[:2])+1
        assert set(pages)==set(comp)
        total=0
        for ref,part in comp.items():
            key=part['footprint']
            if key not in library:library[key]=shape(key)
            item=library[key]
            ids={v[0] for v in item['pads'] if v[0]}
            assert ids==set(part['pins']),(ref,key,ids,part['pins'])
            x,y,u,v=item['court'] or item['box']
            total+=(u-x)*(v-y)
        dump(target/(tag+'-parts.json'),dict(board=tag,edges=edges,old=old,parts=comp,pages=pages,
            data={k:library[k] for k in sorted({x['footprint'] for x in comp.values()})}))
        print(tag,len(comp),round(total,2),len(edges),'edges',flush=True)
    print('library',len(library),'missing courtyard',[k for k,v in library.items() if not v['court']])
    print('KIID_PATH',','.join(x for x in dir(p.KIID_PATH) if not x.startswith('_')))


if __name__=='__main__':
    measure(Path(sys.argv[1]))
