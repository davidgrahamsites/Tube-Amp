"""Check the space for a separate assembly fixture. Do not shrink the keys to clear a conflict."""
from keying import distance,EDGE,read,E,json,sys,assign
from itertools import product
from collections import Counter

def cards():
    return {k:json.loads((E/(v+'.js')).read_text().split(',',1)[1].rstrip(')\n'))['design'] for k,v in [('main','direct'),('power','power'),('reverb','reverb')]}
def blocked(name,box,base,board):
    parts=board['parts']
    hits={};below={}
    x,y,p,q=box
    for _,a,b in board['outline']:
        rect=[min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])]
        if distance(box,rect)<1:hits['cut']=True;break
    for ref,t in parts.items():
        if ref==name or t.get('rear'):continue
        if distance(box,t['yard'])>=EDGE-1e-6:continue
        if t['kind'] in ('land','omit') or not t['height'] or t['height']>base-3: hits[ref]=t['height']
        else:below[ref]=round(base-t['height'],3)
    return hits,below
def evaluate(old,boards):
    bases=(0,4,6)
    locations={};design={ref:t['board']for ref,t in old['design'].items()}
    screened=0
    for ref,t in old['design'].items():
        board=boards[design[ref]]
        yard=board['parts'][ref]['yard']
        valid=[]
        for side,c in old['positions'][ref].items():
            axis=1 if side in ['left','right']else 0
            v=c['xy']
            # Never shift a witness block outside the connector side already covered.
            travel=max(0,(yard[axis+2]-yard[axis]-v[axis+2]+v[axis])/2)
            for step,base in product(range(-int(travel*2),int(travel*2)+1),bases):
                box=[round(a+(step/2 if i%2==axis else 0),4)for i,a in enumerate(v)]
                conflicts,below=blocked(ref,box,base,board)
                screened+=1
                if not conflicts:
                    trial=dict(xy=box,side=side,shift=step/2,base=base,over=below,conflicts=[])
                    valid.append(trial)
        valid.sort(key=lambda a:(a['base'],len(a['over']),abs(a['shift'])))
        locations[ref]={str(i):t for i,t in enumerate(valid)}
    choice=assign(locations,design,sorted(locations,key=lambda k:len(locations[k])))
    return dict(positions={k:locations[k][j]for k,j in choice.items()},open=sorted(set(design)-set(choice)),cases=screened)
def test():
    base=read('keying')['trials'];boards=cards()
    results={k:evaluate(v,boards)for k,v in base.items()}
    for k,s in results.items():
        print(k,len(s['positions']),s['cases'],s['open'],Counter(t['base']for t in s['positions'].values()))
    for k in ('J1112','J1104'):print(k,results['goal']['positions'].get(k))
    return dict(trials=results,source='Fixed P1 Main, Power and Reverb. No credit for clearing any old parts after the proposed moves.',
                limits='Study a bridge above low parts. Reserve 3 mm above nominal component tops as a mechanical screen only. Check electrical isolation, working space, actual plug sides, insertion order, board support, cable exit and manufacturability separately.',
                physical=False,approved=False)
if __name__=='__main__':
    assert __debug__
    file=E/'fixture.json';s=json.dumps(test(),sort_keys=True,indent=1)+'\n'
    if sys.argv[1:]==['--save']:file.write_text(s)
    assert file.read_text()==s
