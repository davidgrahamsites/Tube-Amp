"""Compare KiCad SVG plots with the pad positions, including the two different stencil patterns."""
from collections import Counter
from pathlib import Path
from math import hypot
from xml.etree import ElementTree as ET
import json,re,sys
from shapely import Polygon,Point,box,union_all,STRtree
from board_model_g import Layout,READ,pads

def shape_file(path):
    root=ET.parse(path).getroot()
    assert root.get('viewBox').startswith('0.0000 0.0000 297.')
    assert all(el.get('transform')in (None,'translate(0 0) scale(1 1)')for el in root.iter())
    for el in root.iter():
        d=el.get('d','').strip()
        if re.fullmatch(r'M[\s\d.,-]+Z',d)and 'stroke:none'in el.get('style',''):
            yield Polygon([tuple(map(float,p.split(',')))for p in d[1:-1].split()])
        if el.tag.endswith('}circle'):
            yield Point(float(el.get('cx')),float(el.get('cy'))).buffer(float(el.get('r')))


def regions(folder):
    b=Layout(folder)
    geometry=READ(folder/'fine.json')
    for r,pose in geometry['positions'].items():
        side=pose[3] if len(pose)>3 else 'F'
        for n,x,y,w,h,rad,dx,dy in pads(pose,b.shapes[r]):
            if not n:continue
            for face in ('F','B')if dx else (side,):
                x1,y1=90+x,65+y
                item=(r,n,face)
                yield item,'Cu',x1,y1,w,h
                over=.08 if r=='U5'else .14 if r=='U2'else 0.
                if (r,n)==('U2','33'):
                    yield item,'Mask',x1,y1,4.11,4.36
                    yield item,'Paste',x1,y1,4.11,4.36
                else:
                    yield item,'Mask',x1,y1,w+over,h+over
                    if dx or r.startswith('TP'):continue
                    if r=='U5'and n in ('5','6'):
                        for sign in (-1,1):yield item,'Paste',x1,y1+sign*.63,.28,1.06
                    elif r=='U5'and n in ('1','4','7','10'):
                        if w>h:yield item,'Paste',x1,y1+(.0125 if y1<116 else -.0125),.60,.275
                        else:yield item,'Paste',x1+(.0125 if x1<158.4 else -.0125),y1,.225,.65
                    else:yield item,'Paste',x1,y1,w,h


def compare(folder):
    plots={face+'_'+layer:[] for face in ('F','B')for layer in ('Cu','Mask','Paste')}
    for target in plots:
        path=folder/'plots'/('T05_Return-'+target+'.svg')
        plots[target]=list(shape_file(path))
    trees={key:STRtree(v)for key,v in plots.items()}
    checked=Counter()
    assigned={f:set()for f in plots}
    devices={}
    for (ref,n,side),layer,x,y,w,h in regions(folder):
        code=side+'_'+layer
        window=box(x-w/2,y-h/2,x+w/2,y+h/2)
        match=[i for i in trees[code].query(Point(x,y))if i not in assigned[code]and
            max(abs(u-v)for u,v in zip(plots[code][i].bounds,window.bounds))<.00024]
        assert len(match)==1,(ref,n,code,x,y,w,h,[plots[code][i].bounds for i in trees[code].query(Point(x,y))][:3])
        checked[code]+=1
        assigned[code].add(match[0])
        if ref in ('U2','U5'):
            devices.setdefault((ref,code),[]).append(plots[code][match[0]])
    for f,items in plots.items():
        if f.endswith('_Paste'):assert len(items)==checked[f]
        if f.endswith('_Mask'):assert len(items)-checked[f]==4
    counts={}
    for key,shapes in devices.items():
        ref,layer=key
        polys=list(union_all(shapes).geoms)
        clearance=min(p.distance(q)for i,p in enumerate(polys)for q in polys[:i])
        assert len(polys)==(33 if ref=='U2'else 12 if layer=='F_Paste'else 10)
        assert clearance>.099
        counts[ref+'_'+layer]=dict(shapes=len(shapes),islands=len(polys),
            min_gap_mm=round(clearance,5),area_mm2=round(sum(p.area for p in polys),6))
    return dict(counts=dict(checked),plotted_shapes=sum(checked.values()),packages=counts,
        hold=True,release=False,hardware_verified=False)


if __name__=='__main__':
    assert __debug__
    folder=Path(sys.argv[1]).resolve()
    out=compare(folder)
    path=folder/'apertures.json'
    if '--check' in sys.argv:assert out==READ(path)
    else:path.write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print('windows_g.py',out['counts'],out['packages'])
