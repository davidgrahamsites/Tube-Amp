"""Tessellate the reopened STEP solids. Preserve each component's scale, axis and color."""
import sys,json,zlib,base64
from schedule import DATA,DRAW,PRODUCT
from forms import PALETTE,bounds,Part
from references import digest
import MeshPart
def shape(v):
    raw=PRODUCT/v['step']
    assert digest(raw)==v['sha256']
    block=Part.read(str(raw))
    assert block.isValid() and bounds(block)==v['bounds'] and len(block.Solids)==v['solids']==len(v['colors'])
    pieces=[]
    total=0
    for piece,(color,role)in zip(block.Solids,v['colors']):
        # Use a coarse angular limit only for the illustrative tank springs.
        spring=(v['key']=='TANK' and 60 < piece.BoundBox.XLength < 63)or role=='spring'
        if spring:
            surf=MeshPart.meshFromShape(Shape=piece,LinearDeflection=.065,AngularDeflection=.52,Relative=False)
            xyz,faces=surf.Topology
        else:xyz,faces=piece.tessellate(.065)
        assert faces and xyz
        total+=len(faces)
        points=[round(t,4)for q in xyz for t in [q.x,q.y,q.z]]
        pieces.append([PALETTE[color],role,color,points,[i for triangle in faces for i in triangle]])
    return pieces,total
def main(save):
    group=json.loads((DATA/'chassis.json').read_bytes())['parts']
    drawings=json.loads((DRAW/'receipts.json').read_bytes())
    measure={};models={}
    for key,v in group.items():
        item={a:b for a,b in v.items()if a not in ('colors','intersections','pairs','near','holes','datums','probe','volume_mm3')}
        item['sources']=[]
        for k in [v['drawing']]+v.get('more',[]):
            source=drawings[k]
            if 'url'in source:
                url=source['url']
                pg=source.get('page',v.get('page',1)if k==v['drawing']else 1)
                if '.pdf' in url.lower() and '#'not in url and pg!=1:url+='#page='+str(pg)
            elif 'path'in source:url=source['path']
            else:url='../../../../../'+source['file']
            item['sources'].append(url)
        bodies,total=shape(v)
        packed=base64.b64encode(zlib.compress(json.dumps(bodies,separators=(',',':')).encode(),8)).decode()
        measure[key]=total
        models[key]=dict(item,mesh=packed)
    path=DATA/'hardware.js'
    data='window.RenegadeParts='+json.dumps(models,separators=(',',':'),ensure_ascii=False)+';\n'
    proof=DATA/'mesh.json'
    if save:path.write_text(data)
    assert path.read_text()==data
    report=json.dumps(dict(source=digest(DATA/'chassis.json'),drawings=digest(DRAW/'receipts.json'),payload=digest(path),
                           triangles=measure),sort_keys=True,indent=2)+'\n'
    if save:proof.write_text(report)
    assert proof.read_text()==report
    print('Current meshes',len(measure),'triangles',sum(measure.values()),'bytes',len(data))
if __name__=='__main__':main(sys.argv[1:]==['--save'])
