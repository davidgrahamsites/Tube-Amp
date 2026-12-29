"""Compare the selector, T1 contactors and driver profiles to their own reference studies."""
from schedule import DATA,PRESENT,PRODUCT,DRAW
from hashlib import sha256
import sys,json,math
sys.path.insert(0,str(PRESENT))
from geometry import spans,inside,check_transform,transform
from assembly import arrange,rotate
from sources import inputs
from top_checks import selector
def sha(p):return sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_bytes())
def rounded(a):return [round(n,5)for n in a]
def center(b):return [(i+j)/2 for i,j in zip(b,b[3:])]
def room(a,b):
    assert inside(b,a)
    return rounded([(u-v)*(1 if i<3 else -1)for i,(u,v)in enumerate(zip(b,a))])
def switches(parts,plan,src):
    b=plan['boxes']
    knob=parts['CA10']
    previous=selector(plan,src)
    assert knob['rear_mm']==src['selector']['dimensions_mm']['panel_to_rear_end']==102.7
    assert knob['pattern_check']['verified']==5 and knob['pattern_check']['pitch']==[36,36]
    region=b['selector'];mx,_,mz=center(region)
    # Model +Z points toward the rear panel. Use its inside surface as the reference.
    axes=[[1,0,0],[0,0,-1],[0,1,0]]
    check_transform(axes)
    seat=previous['parts']['front'][4]
    frame=transform([mx,seat,mz],axes,knob['bounds'])
    spare=room(region,frame)
    assert spare==[.25,5.3,5.,.25,12.,5.],spare
    data=dict(selector=dict(bound=rounded(frame),reserved=region,spare=spare,face_at=seat,
        front_before_panel=previous['available_stem'],flanges_mm=48,full_handle=False),contactors={})
    body=parts['LP1K']
    assert body['pattern_check']['verified']==4 and body['pattern_check']['pitch']==[35,50]
    for tag,axes in [('K1',[[0,0,1],[0,-1,0],[1,0,0]]),('K2',[[1,0,0],[0,0,-1],[0,1,0]])]:
        check_transform(axes)
        block=b[tag]
        mx=center(block)
        offset=center(transform([0,0,0],axes,body['bounds']))
        pt=rounded([u-v for u,v in zip(mx,offset)])
        solid=transform(pt,axes,body['bounds'])
        spare=room(block,solid)
        assert sorted(spare)==[.5,.5,3.,3.,5.,5.]
        data['contactors'][tag]=dict(reserved=block,alternative_center=pt,axes=axes,
              bound=rounded(solid),volume=spans(solid),spare=spare,unallocated_depth=6.,
              extra_block_mm=31,with_block_remaining=6-31)
    return data
def speakers(parts,plan,cfg,fit):
    original=cfg['comparison_10']
    small=cfg['speaker']
    other=rotate(plan,original)
    aft=rotate(plan,small)
    assert len(other['hits'])==31 and other['hits']==fit['controls']['comparison_10']['hits']
    assert not aft['hits'] and not fit['speaker']['hits']
    jet=parts['JET'];sp=parts['SPK'];a=parts['RC96'];b=parts['RC109']
    assert jet['rim_check']['back']==95.5 and jet['rim_check']['front']==7
    assert sp['size']==[209.2,209.2,89]and len(sp['holes'])==8
    assert all(x['rim_check']['verified']==8 for x in (jet,a,b))
    assert a['bolt_circle']==b['bolt_circle']==243.8 and a['holes_assumed'] and b['holes_assumed']
    assert a['opening_mm']==b['opening_mm']==[5.8,5.8]
    front=6;target=5;lip=[295,298]
    projections=[q['projection_mm']+front for q in [a,b]]
    assert projections==[102.5,115.2]
    spacing=round(a['bolt_circle']/2-(231.9+5.8)/2,5)
    assert spacing==3.05
    limit=round(155-115-24.88-2*target,5)
    height=round(190+.5*b['bolt_circle']*math.cos(math.pi/8),4)
    assert height>max(lip)
    return dict(faital=dict(model=sp['size'],checks=aft['count'],flags=len(aft['hits'])),
      jensen=dict(model=jet['size'],projection=jet['projection_mm'],checks=other['count'],flags=len(other['hits']),
                  profile_limit=original['rear_profile'][-1][1],source=original['picture']),
      eminence=dict(difference_mm=round(projections[1]-projections[0],4),projection_6=projections,
                    holes_assumed=True,depth_at_lip=limit,deficit=round(front-limit,4),
                    highest_bolt_best_clocking=height,lip=lip,nominal_inner_edge=spacing))
def solve():
    root=DATA/'chassis.json'
    docs=read(root)['parts']
    for key in ['CA10','LP1K','SPK','JET','RC96','RC109']:
        assert docs[key]['sha256']==sha(PRODUCT/docs[key]['step'])
    cfg=read(PRESENT/'layout.json')
    saved=read(PRESENT/'evidence/fit.json')
    src=inputs();p=arrange(cfg,src)
    files=[root,DRAW/'receipts.json',PRESENT/'layout.json',PRESENT/'evidence/fit.json']
    return dict(power=switches(docs,p,src),drivers=speakers(docs,p,cfg,saved),
      inputs={f.name:sha(f)for f in files},units='mm',physical=False,production=False,
      scope='Compare switched hardware with allocations only. The speaker screens use their published project profiles, not STEP approximations of cone, lead or motor shape. The Eminence lip result is a separate tray case.')
if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    value=solve()
    out=DATA/'outlines.json';s=json.dumps(value,sort_keys=True,indent=1,ensure_ascii=False)+'\n'
    if '--save'in sys.argv:out.write_text(s)
    assert out.read_text()==s
    print(value['power']['selector'],value['drivers'])
