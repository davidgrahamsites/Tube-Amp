"""Compare a saved placement and route recipe on another stack. Do not change native designs."""
from job import Path,sys,read,E,dump,run
from collections import Counter
from math import hypot


def report(q):
    lengths=Counter()
    for name,layer,x,y,u,v,w in q['tracks']:
        lengths[layer]+=hypot(x-u,y-v)
    return dict(segments=len(q['tracks']),vias=len(q['vias']),misses=q['missed'],
                length_mm_by_layer={k:round(x,3) for k,x in sorted(lengths.items())})


def compare(folder,tag,count):
    saved=read(E/(tag+'-routing.json'))
    n=read(E/(tag+'-native.json'))['layers']
    recipe=saved['recipe'].copy()
    assert count!=n
    recipe['trial_layers']=count
    if count==2:recipe['plane_layers']=[]
    # Keep any fixed front-face segments on the front. No silent layer reassignment.
    assert all(item[1]<count for item in recipe.get('fixed',[]))
    trial='stack'+str(count)
    f=folder/(tag+'-'+trial+'-job.json')
    dump(f,recipe)
    run(folder,tag,trial,f)
    result=read(folder/(tag+'-'+trial+'.json'))
    assert saved['placement']==result['placement'] and saved['source']==result['source']
    study=dict(board=tag,placement=saved['placement'],source=saved['source'],saved_layers=n,
          original=report(saved),trial_layers=count,trial=report(result),kiCad_verified=False,release=False)
    dump(folder/(tag+'-'+trial+'-report.json'),study)
    print(tag,count,study['trial']['vias'],len(study['trial']['misses']),flush=True)


if __name__=='__main__':
    for item in sys.argv[2:]:
        tag,layers=item.split(':')
        compare(Path(sys.argv[1]),tag,int(layers))
