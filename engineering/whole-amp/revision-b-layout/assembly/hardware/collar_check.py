"""Check the illustrative retainer with the existing socket. No supplier fit data is implied."""
from forms import *
from schedule import DATA,PRESENT,PRODUCT
from references import digest
import json,itertools
def load(key):
    record=json.loads((DATA/'chassis.json').read_bytes())['parts'][key]
    source=PRODUCT/record['step']
    assert digest(source)==record['sha256']
    sh=Part.read(str(source))
    assert sh.isValid()and len(sh.Solids)==record['solids']
    return record,sh
def access(a,b):
    return all(a[i]<=b[3+i]+.00005 and b[i]<=a[3+i]+.00005 for i in range(3))
def verify():
    clip,c=load('CLIP')
    socket,t=load('V56')
    assert clip['display_only']and clip['show_body']=='V56'
    assumptions=clip['assumed']
    # Use the actual solid geometry. Include the cap and foot touch planes.
    cb=[(o,bounds(o))for o in c.Solids]
    tb=[(o,bounds(o))for o in t.Solids]
    pairs=list(itertools.product(cb,tb))
    possible=[(q,w)for (q,a),(w,b)in pairs if access(a,b)]
    collisions=[round(q.common(w).Volume,6)for q,w in possible]
    assert possible and max(collisions)<=.00001,collisions
    pitch=assumptions['installed_pitch']
    assert pitch==40 and clip['clip_check']['illustrated']==[[-20,0],[20,0]]
    rows=[]
    # Probe the existing socket slots at the two assumed center positions.
    for assumed in [pitch,47]:
        vols=[]
        for side in (-1,1):
            probe=post(side*assumed/2,0,-5.5,3,2.8)
            samples=tb+cb if assumed==pitch else tb
            vols.append(round(sum(probe.common(shape).Volume for shape,bb in samples if access(bounds(probe),bb)),5))
        rows.append(dict(assumed_pitch=assumed,width=round(assumed+assumptions['ear_width'],5),
                         probe_overlap=vols,both_parts=(assumed==pitch)))
    assert rows[0]['probe_overlap']==[0,0]and min(rows[1]['probe_overlap'])>0,rows
    case=json.loads((PRESENT/'layout.json').read_bytes())
    old=json.loads((PRESENT/'evidence/fit.json').read_bytes())
    sizes=old['components']['valves']['parts']
    result={}
    for k in ['V5','V6']:
        room=case['assemblies'][k]['bounds']
        axis=sizes[k]['axis'];seat=axis[2]
        lx,ly,lz,hx,hy,hz=bounds(Part.makeCompound([c,t]))
        combined=[axis[0]+lx,axis[1]+ly,seat-hz,axis[0]+hx,axis[1]+hy,seat-lz]
        margins=[round((v-q)*(1 if i<3 else -1),5)for i,(v,q)in enumerate(zip(combined,room))]
        assert min(margins)>0
        room_x=room[3]-room[0]
        assert room_x==51
        result[k]=dict(bounds=[round(v,5)for v in combined],room=room,gaps=margins,
                       width_left=[round(room_x-v['width'],5)for v in rows])
    assert result['V5']['width_left']==[3.4,-3.6]
    return dict(clip=clip['sha256'],tube=socket['sha256'],layout=digest(PRESENT/'layout.json'),fit=digest(PRESENT/'evidence/fit.json'),
           shape_pairs=len(pairs),possible=len(possible),max_overlap_mm3=max(collisions),cases=rows,installation=result,
           units='mm',illustrative=True,physical=False,approved=False,source=clip['drawing'],
           limits='The 40 mm study checks clip and socket with two 3 mm probes. The 47 mm comparison checks only the socket and the same assumed foot width. No confirmed retainer dimensions, preload, contact stress, vibration, heat, tool or removal test.')
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    data=verify()
    fn=DATA/'clip_fit.json';out=json.dumps(data,indent=1,sort_keys=True)+'\n'
    if '--save'in sys.argv:fn.write_text(out)
    assert out==fn.read_text()
    print('Retainer',data['shape_pairs'],data['possible'],data['cases'],data['installation'])
