"""Export two-piece witness blocks. Verify all nominal and erroneous partial insertions with FreeCAD."""
from pathlib import Path
from keying import read,E,SOCKET,PIN,PITCH,dimensions,sys,json
from hashlib import sha256
sys.path.insert(0,str(E.parent/'geometry'))
from solids import Package,Part,V,box,joined
OUT=E.parent/'fixtures'
HEIGHT=3.5
FULL=2.75
GAP=.35
LID=1.80
DEPTH=1.0
def coords(i,n):
    m=n//2
    return ((i%m-(m-1)/2)*PITCH,(.5-i//m)*PITCH)
def make(word):
    n=word['n'];w,d=dimensions(n)
    sample=Package(dict(pins=[['1',0,0]],spec=dict(x=w,y=d,z=HEIGHT+GAP+LID,style='trial',stand=0,lead=0,pitch=PITCH),example='key'))
    base=box(0,0,0,w,d,HEIGHT)
    top=box(0,0,HEIGHT+GAP,w,d,LID);extra=[]
    for i in word['pins']:
        x,y=coords(i,n)
        base=base.cut(box(x,y,-.5,SOCKET,SOCKET,HEIGHT+1))
        extra.append(box(x,y,HEIGHT-FULL,PIN,PIN,FULL+GAP))
    sample.put(base,'navy','guide')
    sample.put(joined(top,*extra),'orange','key')
    assert len(sample.shapes)==2
    return sample
def halves(path):
    obj=Part.read(str(path))
    assert obj.isValid() and len(obj.Solids)==2
    return sorted(obj.Solids,key=lambda t:t.BoundBox.ZMin)
def check(save):
    choices=read('fixture')['trials']['goal']['positions']
    patterns=read('keying')['trials']['goal']
    existing={}if save else read('witness')['blocks']
    blocks={};bodies={}
    for key,word in sorted(patterns['design'].items()):
        path=OUT/(key+'.step')
        if save:
            pack=make(word)
            result=pack.export(path)
            blocks[key]=dict(result,step=path.name,sha256=sha256(path.read_bytes()).hexdigest())
        else:
            assert existing[key]['sha256']==sha256(path.read_bytes()).hexdigest()
            blocks[key]=existing[key]
        bottom,cap=halves(path)
        assert abs(bottom.distToShape(cap)[0]-(SOCKET-PIN)/2)<1e-5
        assert bottom.common(cap).Volume<1e-6
        bodies[key]=(bottom,cap)
    results=[]
    for a,b,rotation,count in patterns['test']['cases']:
        cap=bodies[a][1].copy()
        if rotation&1:cap=cap.mirror(V(),V(1,0,0))
        if rotation&2:cap=cap.mirror(V(),V(0,1,0))
        cap.translate(V(0,0,FULL-DEPTH))
        clash=cap.common(bodies[b][0]).Volume
        assert abs(clash-count*PIN**2*DEPTH)<1e-5,(a,b,rotation,clash,count)
        results.append([a,b,rotation,round(clash,5)])
    assert len(results)==123 and len(blocks)==9
    assert choices['J1112']['over']==dict(R220=3.55)
    drawing=json.loads((E.parent/'drawings/receipts.json').read_bytes())['RT0603BRD0776K8L']
    assert drawing['sha256'].startswith('6a4a6b3212')
    assert choices['J1112']['base']==4
    print('Witness blocks',len(blocks),'bad combinations',len(results),'smallest overlap',min(t[-1]for t in results))
    out=dict(blocks=blocks,unit='mm',shoulder_gap=GAP,height=HEIGHT,cap=LID,engagement=FULL,probe=DEPTH,
             stop_checks=results,min_intersection_mm3=min(t[-1]for t in results),
             r220=dict(source=drawing,base=4,thickness=.45,tolerance=.10,solder_allowance=.15,fixture_allowance=.2,
                        bare_gap=round(4-.45-.1,2),trial_gap=round(4-.45-.1-.15-.2,2)),
             note='A separate fixture study. The assumed allowances need measurement. No electrical contact, coding retention, insulation rating, fixture support or insertion sequence has been established.',
             physical=False,accepted=False)
    fn=E/'witness.json'
    if save:fn.write_text(json.dumps(out,sort_keys=True,indent=1)+'\n')
    assert json.loads(json.dumps(out))==read('witness')
if __name__=='__main__':
    assert __debug__
    check(sys.argv[1:]==['--save'])
