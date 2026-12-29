"""Section the board-mounted control trial. Check actual positions, round cases and terminal reaches."""
import os,sys,json,itertools,math
from definition import *
sys.path.insert(0,str(BASE/'geometry'))
from inspect_fit import place,register,model,Part,V,bounds
from library_fit import gauges
from references import digest
def check():
    data=json.loads((DATA/'panel_native.json').read_text())
    assert data['sha256']==digest(CAD/(KEY+'.kicad_pcb'))
    case=json.loads((DATA/'panel_cases.json').read_text())
    objects={};points={};near=[];sizes={}
    for name,p in data['parts'].items():
        q=design()[name];part=q['package']
        if part==PH:
            file=model(dict(key='',file=p['models'][0]['file']))
            shape=Part.read(str(file))
            contacts=gauges(p,shape,[0,0],data['thickness'])
        else:
            path=PKG/case[part]['file']
            assert digest(path)==case[part]['sha256']
            shape=Part.read(str(path))
            regs=register(p,shape,case[part]['colors'],[0,0])
            contacts=[[a,m,s]for a,x,y,m,s in regs]
        assert len(contacts)==len(q['pads'])
        points[name]=contacts
        obj=place(shape,p,[0,0],data['thickness'])
        bb=bounds(obj)
        sizes[name]=bb
        objects[name]=obj
    for a,b in itertools.combinations(objects,2):
        x,y=objects[a],objects[b]
        if any(max(sizes[a][i],sizes[b][i])-min(sizes[a][i+3],sizes[b][i+3])>12 for i in range(3)):continue
        dist=x.distToShape(y)[0]
        vol=x.common(y).Volume if dist<.0001 else 0.
        near.append([round(dist,5),a,b,round(vol,6)])
    bare=[(n,r)for n,w in points.items()for r in w if r[2] is None or r[2]<=0]
    output=dict(boards=data['sha256'],contacts=points,failed=bare,bounds=sizes,nearest=sorted(near),tested_pairs=math.comb(len(objects),2),
            count=sum(map(len,points.values())),intersections=[v for v in near if v[-1]>.0001],
            assumptions='Solder tails are shown cut to length. Check untrimmed length, tab width, keyed contacts, plated holes and dry insulation. No force or temperature data.')
    print('panel probes',output['count'],bare,'smallest',output['nearest'][:5],flush=True)
    blob=json.dumps(output,indent=2,sort_keys=True)+'\n'
    f=DATA/'panel_fit.json'
    if sys.argv[1:]==['--save']:f.write_text(blob)
    assert f.read_text()==blob
if __name__=='__main__':check()
