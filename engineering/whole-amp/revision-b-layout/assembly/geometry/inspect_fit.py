"""Read back the portable STEP files independently. Measure registration and neighbor intersections."""
from pathlib import Path
import os,json,math,csv,sys,collections,itertools
from registry import registry,PKG
from references import OUT,digest
from solids import V,X,Z,Part,App,bounds,box
KLIB=os.environ.get('KICAD10_3DMODEL_DIR','/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels')
def model(rec):
    if rec['key']:return PKG/rec['file']
    return Path(rec['file'].replace('${KICAD10_3DMODEL_DIR}',KLIB))
def intersect(a,b):
    return all(min(a[i+3],b[i+3])-max(a[i],b[i])>.001 for i in range(3))
def angles(p,q):
    return (q['angle']-p['angle'])*(-1 if p['back']else 1)
def padpart(p,q,shift):
    x,y=q['local']
    x-=shift[0]
    y-=shift[1]
    w,h=q['size']
    # A thin prism in the top 0.05 mm, inset at each edge for mask and corner rounding.
    region=box(x,y,-.001,w*.9,h*.9,.051)
    region.rotate(V(x,y,0),Z,angles(p,q))
    return region
def register(p,shape,labels,shift):
    pins=collections.defaultdict(list)
    for j,(_,tag) in enumerate(labels):
        if tag.startswith('pin'):pins[tag[3:]].append(shape.Solids[j])
    sites=collections.defaultdict(list)
    for q in p['pads']:
        if q['pin']:sites[q['pin']].append(q)
    results=[]
    assert set(pins)==set(sites),(set(pins),set(sites))
    for n,parts in pins.items():
        lands=sites[n]
        if lands[0]['drill'][0]:
            assert len(parts)==len(lands)
            for q in lands:
                xx,yy=q['local']
                xx-=shift[0]
                yy-=shift[1]
                # Probe the actual exported solids. Check radius at both board faces.
                s=next((v for v in parts if v.isInside(V(xx,yy,-.1),.00001,False)),None)
                assert s is not None,(p['fp'],n,xx,yy)
                radius=0
                for z in (-.02,-1.56):
                    sections=s.slice(Z,z)
                    assert sections,(p['fp'],n,z)
                    for wire in sections:
                        for pt in wire.discretize(Deflection=.001):
                            radius=max(radius,math.hypot(pt.x-xx,pt.y-yy))
                gap=min(q['drill'])-2*radius
                results.append([n,round(xx,5),round(yy,5),'diameter_gap_mm',round(gap,5)])
        else:
            for sh in parts:
                volume=sum(sh.common(padpart(p,q,shift)).Volume for q in lands)
                results.append([n,None,None,'pad_contact_mm3',round(volume,7)])
    return results
def place(sh,p,shift,t):
    shape=sh.copy()
    if any(shift):shape.translate(V(*shift,0))
    if p['back']:shape.rotate(V(),X,180)
    shape.rotate(V(),Z,p['angle'])
    shape.translate(V(p['xy'][0],-p['xy'][1],-t if p['back'] else 0))
    return shape
def check():
    data,rows,family=registry()
    record=json.loads((OUT/'models.json').read_text())
    assert rows==record['places']
    models=record['models']
    reg={}
    cache={}
    decks=collections.defaultdict(dict)
    inspected={}
    for row in rows:
        if row['omit']:continue
        name,ref,k=row['board'],row['ref'],row['key']
        board=data[name]
        p=board['parts'][ref]
        path=model(row)
        if path not in cache:
            sh=Part.read(str(path))
            assert sh.Solids and sh.isValid(),(ref,path)
            cache[path]=sh
            if k:assert digest(path)==models[k]['sha256']
            else:inspected[row['file']]=dict(sha256=digest(path),bounds=bounds(sh))
        sh=cache[path]
        if k:
            signature=(k,tuple(row['shift']),tuple((q['pin'],*q['local'],*q['size'],*q['drill'],angles(p,q))for q in p['pads']if q['pin']))
            if signature not in reg:
                reg[signature]=register(p,sh,models[k]['colors'],row['shift'])
                print('contacts',name,ref,k,flush=True)
            pins=reg[signature]
        else:pins=[]
        s=place(sh,p,row['shift'],board['thickness'])
        decks[name][ref]=(s,bounds(s),pins)
    screen={}
    for name,parts in decks.items():
        print('Checking neighbors',name,len(parts),flush=True)
        pairs=[]
        close=0
        conflicts=[]
        for (ra,(a,ba,_)),(rb,(b,bb,_))in itertools.combinations(parts.items(),2):
            if not intersect(ba,bb):continue
            close+=1
            if a.distToShape(b)[0]>.001:continue
            vol=a.common(b).Volume
            pairs.append([ra,rb,round(vol,5)])
            if vol>.0001:
                print('collision',name,ra,rb,vol,flush=True)
                conflicts.append(pairs[-1])
        screen[name]=dict(bodies={r:{'bounds':v[1],'leads':v[2]} for r,v in parts.items()},
                all_pairs=math.comb(len(parts),2),near_pairs=close,touching=pairs,conflicts=conflicts)
    probes=[(name,ref,lead)for name,p in decks.items()for ref,(_,_,lst)in p.items()for lead in lst]
    missed=[x for x in probes if x[-1][-1]<=0]
    out=dict(library=inspected,sets=screen,contacts=len(probes),missed=missed,models=digest(OUT/'models.json'))
    print('contact tests',len(probes),'nonpositive',len(missed),missed[:4])
    print('overlap count',sum(len(s['conflicts'])for s in screen.values()))
    result=json.dumps(out,sort_keys=True,separators=(',',':'))+'\n'
    if sys.argv[1:]==['--save']:(OUT/'clearance.json').write_text(result)
    assert (OUT/'clearance.json').read_text()==result
if __name__=='__main__':
    assert __debug__
    check()
