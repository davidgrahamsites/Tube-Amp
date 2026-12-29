"""Write current off-board components and verify the actual exchanged geometry in FreeCAD."""
from schedule import *
from forms import *
from magnetic import MAGNETS
from power import POWER
from tubes import TUBES
from controls import PANEL
from references import digest
import os,sys,tempfile,itertools
import originals,power,acoustic,plug_cases,converter,mable,pilots,screen,driver_trials,switches,retainer
METHODS={**originals.METHODS,"clip":retainer.model,"cam":switches.cam,"tesys":switches.tesys,"rc":driver_trials.body,"tornado":driver_trials.body,"f215":pilots.f215,"irm":pilots.irm,"mgj":pilots.mgj,"hsa":screen.hsa,"open_ei":mable.study,"thm":converter.build,**MAGNETS,**POWER,**TUBES,**PANEL,**acoustic.METHODS,**plug_cases.METHODS}
def overlap(a,b):
    return all(min(a[i+3],b[i+3]) > max(a[i],b[i])+.0002 for i in range(3))
def verify(spec,p,datum):
    shape=Part.read(str(p))
    limit=bounds(shape)
    dims=[round(v-u,5)for u,v in zip(limit,limit[3:])]
    if spec['key']in ('LRS','LRS50'):
        datum['case_check']=power.check_supply(shape,spec['key'])
    if spec['key']in ('B3B','RV10'):
        datum['prior_check']=originals.features(shape,spec['key'])
    if spec['key']=='MATR0206':
        datum['tab_check']=mable.check(shape)
    if spec['key']=='CONV':
        datum['pin_check']=converter.check(shape)
    if spec['key']in ('IRM','MGJ'):
        datum['pin_check']=pilots.check(shape,spec['key'])
    if spec['key']=='HSA':
        datum['mount_check']=screen.check(shape)
    if spec['key']=='F215':
        datum['end_check']=pilots.fuse_check(shape)
    if spec['key']in ('RC96','RC109','JET'):
        datum['rim_check']=driver_trials.check(shape,spec['key'])
    if spec['key']in ('CA10','LP1K'):
        datum['pattern_check']=switches.check(shape,spec['key'])
    if spec['key']=='CLIP':
        datum['clip_check']=retainer.check(shape)
    tests=[]
    for i,point in enumerate(datum.get('datums',[])):
        probe=post(*point,2*datum['probe'],.8)
        tests.append(round(sum(probe.common(a).Volume for a in shape.Solids if probe.BoundBox.intersect(a.BoundBox)),6))
    assert all(v==0 for v in tests),(spec['key'],tests)
    pairs=0
    internal=[]
    solids=[(s,bounds(s))for s in shape.Solids]
    for (i,(a,box1)),(j,(b,box2)) in itertools.combinations(enumerate(solids),2):
        if overlap(box1,box2):
            pairs+=1
            vol=a.common(b).Volume
            if vol>.00001:internal.append([i,j,round(vol,5)])
    assert not internal,(spec['key'],internal[:7])
    return dict(size=dims,holes=tests,intersections=internal,pairs=math.comb(len(solids),2),near=pairs,**datum)
def run(mode):
    selected=inventory()
    registry={}
    for key,spec in selected.items():
        print('Check',key,flush=True)
        profile=body(spec)
        detected=METHODS[spec['style']](profile,spec)
        destination=PRODUCT/spec['step']
        with tempfile.TemporaryDirectory()as tmp:
            path=Path(tmp)/spec['step']
            receipt=profile.export(path)
            result=verify(spec,path,detected)
            if mode=='--save':destination.write_bytes(path.read_bytes())
            assert digest(destination)==digest(path)
        registry[key]=dict(basis='Nominal',page=1,**{})|spec|receipt|result|dict(sha256=digest(destination))
    # Preserve the maker file and coordinate system. The OEM solid is a simplified shape.
    oem=PRODUCT/'NMJ6HCD2.stp'
    assert digest(oem)=='db63ec1a42920f5327b208dd20a4665ef3afc582c40a894b8a43e7eef1c6e54e'
    sh=Part.read(str(oem))
    assert sh.isValid() and len(sh.Solids)==1 and sh.Solids[0].isClosed()
    spec=device('EXP','REVERB_EXP','Neutrik NMJ6HCD2','Expression jack','oem','oem',[18.2,19.67,26.53],
        'Unmodified Neutrik solid. The supplier simplifies the plug, pins and case. Confirm the jack opening and PCB support against the actual part.',
        basis='Manufacturer STEP',datum='Maker coordinates',page=1,more=['NMJ'])
    spec['step']=oem.name
    result=verify(spec,oem,{})
    registry['EXP']=spec|result|dict(sha256=digest(oem),colors=[['ink','body']],solids=1,volume_mm3=sh.Volume,bounds=bounds(sh))
    assert {x['step']for x in registry.values()}=={f.name for f in PRODUCT.glob('*.st*p')}
    values=dict(parts=registry,units='mm',release=False,physical=False)
    fn=DATA/'chassis.json'
    output=json.dumps(values,indent=1,sort_keys=True,ensure_ascii=False)+'\n'
    if mode=='--save':fn.write_text(output)
    assert fn.read_text()==output
    print('Reopened',len(registry),'files',sum(r['solids']for r in registry.values()),'solids',sum(len(r['holes'])for r in registry.values()),'mounts',flush=True)
if __name__=='__main__':
    assert __debug__
    run(sys.argv[1] if sys.argv[1:]else '')
