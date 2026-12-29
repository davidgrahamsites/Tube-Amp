"""Check the 3D trial against each header and its neighbors. Keep internal fit flags separate."""
from pathlib import Path
import sys,math,json,hashlib,collections,itertools
from envelopes import get,E
sys.path.insert(0,str(E.parent/'geometry'))
from inspect_fit import App,Part,V,place,model,bounds,digest
def lower(a,b):
    return math.sqrt(sum(max(0,a[i]-b[i+3],b[i]-a[i+3])**2 for i in range(3)))
def convert(pt):return [pt[0],-pt[2],pt[1]]
def pose(shape,data):
    m=App.Matrix()
    for i,axis in enumerate(data['axes']):
        for j,q in enumerate(convert(axis)):setattr(m,'A'+str(j+1)+str(i+1),q)
    m.A14,m.A24,m.A34=convert(data['origin'])
    obj=shape.copy()
    obj.Placement=App.Placement(m)
    bb=bounds(obj)
    x,h,y,a,j,b=data['bounds']
    assert max(abs(r-s)for r,s in zip(bb,[x,-b,h,a,-y,j]))<.001,(data['part'],bb)
    return obj
def gap(a,b):
    sep=a.distToShape(b)[0]
    if sep>.0001:return [round(sep,5),0]
    common=a.common(b)
    assert common.isValid()
    return [round(sep,5),round(common.Volume,5)]
def shifted(body,normal,length):
    trial=body.copy()
    trial.translate(V(*convert(normal))*length)
    return trial

def stop_check(plug,header,part,normal):
    # Check the first rigid contact on both sides. Retain the failed floor-only PH study.
    # PH inter-cavity rib end 3.70 minus start of the full wall 1.15 + 0.68.
    # EH floor 1.10 above the board minus nose elevation 1.00.
    first=round(3.70-(1.15+.68),2) if part in ('PH2','PH3','PH4') else .1
    assert part in ('PH2','PH3','PH4','EH2')
    study={};stop=None
    for change in [-.01,0,.01]:
        trial=shifted(plug,normal,first+change)
        if change==0:stop=trial
        study[str(change)]=gap(trial,header)
    assert study['-0.01'][1]>.0001 and study['0']==[0,0] and study['0.01'][1]==0,(part,study)
    if part.startswith('PH'):
        floor=shifted(plug,normal,.65)
        study['floor']=gap(floor,header)
        study['ribs']=[bounds(c)for c in floor.common(header).Solids if c.Volume>.0001]
        assert study['floor'][1]>.0001 and len(study['ribs'])==int(part[-1])-1
    return stop,first,study

def neighbors(plug,ref,boxmap,get_part):
    box=bounds(plug)
    near=[];limit=float('inf')
    for dist,k in sorted((lower(box,b),k)for k,b in boxmap.items()if k!=ref):
        if dist>limit+.0001:break
        d,v=gap(plug,get_part(k))
        near.append([d,k,v]);limit=min(limit,d)
    return dict(closest=sorted(near)[0],volume_overlaps=[r for r in near if r[2]>.0001],
                exact=len(near),tested=len(boxmap)-1)

def pairs(observed):
    between=[]
    for a,b in itertools.combinations(observed,2):
        br,x,u=observed[a];n,y,v=observed[b]
        if br!=n:continue
        between.append([round(lower(u,v),5),a,b])
    minreal=float('inf');exact=[]
    for d,a,b in sorted(between):
        if d>minreal+.0001:break
        sep,vol=gap(observed[a][1],observed[b][1]);minreal=min(minreal,sep)
        exact.append([sep,vol,a,b])
    return len(between),sorted(exact)

def prepare():
    boards=get('native')['boards']
    panel=get('panel_native')
    boards['panel']=panel
    boxes={name:{r:v['bounds']for r,v in q['bodies'].items()} for name,q in get('clearance')['sets'].items()}
    boxes['panel']=get('panel_fit')['bounds']
    revised=get('power_case')
    boxes['power'].update({k:v['bounds']for k,v in revised['boxes'].items()})
    boards['power']['parts']['Q201']=revised['changed_part']
    data=get('models')
    inst={(a['board'],a['ref']):a for a in data['places']if a['kind']!='land'}
    catalog=get('chassis')['parts']
    cached={}
    def mounted(br,k):
        if (br,k)in cached:return cached[br,k]
        p=boards[br]['parts'][k]
        if br=='panel':
            a=dict(key='',file=p['models'][0]['file'],shift=[0,0])
            if k!='J902':
                pack=get('panel_cases')[p['fp'].split(':')[-1]]
                a=dict(key='panel',file=pack['file'],shift=[0,0])
        else:a=inst[br,k]
        path=model(a)
        ref=Part.read(str(path))
        shape=place(ref,p,a['shift'],boards[br]['thickness'])
        assert max(abs(s-t)for s,t in zip(bounds(shape),boxes[br][k]))<.001,(br,k,bounds(shape),boxes[br][k])
        cached[br,k]=shape
        return shape
    plugs={}
    def housing(q):
        part=q['part']
        if part not in plugs:
            path=E.parent/'offboard'/catalog[part]['step']
            assert digest(path)==catalog[part]['sha256']
            plugs[part]=Part.read(str(path))
        return pose(plugs[part],q)
    return mounted,housing,boxes

def run():
    mounted,housing,boxes=prepare()
    details={};observed={};displayed={};checks=0
    for ref,q in get('poses')['rows'].items():
        br=q['board'];part=q['part']
        plug=housing(q)
        header=mounted(br,ref)
        box=bounds(plug)
        attached=gap(plug,header)
        near=neighbors(plug,ref,boxes[br],lambda k:mounted(br,k))
        checks+=near['exact']
        observed[ref]=(br,plug,box)
        shown=plug;first=0;section={};view=near
        if attached[1]>.0001:
            shown,first,section=stop_check(plug,header,part,q['axes'][2])
            view=neighbors(shown,ref,boxes[br],lambda k:mounted(br,k))
        displayed[ref]=(br,shown,bounds(shown))
        details[ref]=dict(part=part,mate=attached,**near,unseated=part in ('PC2','KK5'),
                          first=first,section=section,view=view,display_box=bounds(shown))
        print(ref,part,attached,near['closest'],first,section,flush=True)
    pair_count,exact=pairs(observed)
    display_count,display_tests=pairs(displayed)
    assert pair_count==display_count
    flags=[k for k,v in details.items() if v['mate'][1]>.0001]
    others=[k for k,v in details.items()if v['volume_overlaps']]
    result=dict(unit='mm, mm3',rows=details,headers=flags,neighbors=others,
        tested=sum(r['tested']for r in details.values()),exact=checks,paired=pair_count,pair_tests=exact,display_tests=display_tests,
        section_method='For a conflict, move the model out to the PH guide ribs or the EH floor. The section records gap and overlap volume at 0.01 mm inside, at contact and 0.01 mm outside. This is a display stop only.',
        volume_threshold_mm3=.0001,noise=[k for k,v in details.items()if 0<v['mate'][1]<=.0001],
        note='CAD screen. Compare the complete housing with its header separately. Nominal solids may omit cavities, latch detail and compliant contacts. A positive coded volume flags geometric overlap only. Inspect actual samples for engagement and insulation.',
        inputs={k:digest(E/(k+'.json')) for k in ('chassis','models','poses','power_case','panel_fit','clearance')},physical=False,approved=False)
    assert len(details)==58 and pair_count==640 and result['tested']==9316
    assert len(flags)==7 and all(not v['view']['volume_overlaps']for v in details.values())
    print('Header overlaps',len(flags),collections.Counter(details[k]['part']for k in flags),flush=True)
    print('Others',others,'closest plug pair',sorted(exact)[0],flush=True)
    return result
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in ([],['--save'])
    f=E/'mating.json';text=json.dumps(run(),indent=1,sort_keys=True)+'\n'
    if '--save'in sys.argv:f.write_text(text)
    assert f.read_text()==text
