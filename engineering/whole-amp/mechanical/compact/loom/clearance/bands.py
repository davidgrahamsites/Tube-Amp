"""Reserve all bands and check neighboring jackets with the bands installed."""
from routes import load,HERE
from supports import network,arrange
from audit import compare
from surfaces import E
from sources import digest
import json,sys
import numpy as np
from collections import Counter


def allocations():
    cfg,p,t,r=load()
    links=network(cfg,p,t,r)
    big,thin,film=(.50,3.),(.285,5.5),(.160,7.)
    assert thin[0]>2*.13*1.05 and film[0]==2*.080
    priority=('rect','negStart','monitorA')
    def trial(profiles,step=75.):
        return arrange(r,links,profiles,step=step,priority=priority)
    def sample(profiles,step):
        a,_=trial(profiles,step)
        a.pop('routes')
        return a
    choices=[sample(pr,step)for pr in ([big],[thin],[big,thin])for step in (50.,75.)]
    # Include the crowded V5 exit. Do not reduce any equipment or movement limit.
    def reserve(amount,profile,step):
        margin=np.repeat(amount,np.diff(links[1]))
        graph=(links[0]-margin,links[1],
               [(u,v,gap-margin[v])for u,v,gap in links[2]])
        return arrange(r,graph,[profile],step=step,priority=priority)
    prior,old=reserve([.003 if a['key']=='outA' else .040 for a in r],thin,74.4)
    assert prior['matched']==144
    from band_check import body_check,refine,objects
    ix=next(i for i,u in enumerate(r)if u['key']=='outA')
    a,b=links[1][ix:ix+2]
    before=body_check(refine(r[ix]),old[a:b].repeat(2),list(objects(cfg,p,t)),np.array(p['size']))
    assert before[0]<.0151 and before[1]=='V5'
    # One overlap only. Reserve 0.080 mm per layer including adhesive.
    # A 5 mm strip can move 1 mm in either direction within the 7 mm interval.
    shift=(film[1]-5.)/2
    nominal=72.8
    assert nominal+2*shift<75.
    final,rad=reserve([.130]*len(r),film,nominal)
    final.update(strip_width_mm=5.,center_error_mm=shift,spacing_limit_mm=75.,
                 layer_ceiling_mm=.080,station_reserve_mm=.130)
    prior_score,_=compare(r,old)
    previous=dict(wraps=prior['bands'],outA_mm=before[0],max_width_mm=thin[1],
                  outside_gain_mm=thin[0],paired=prior_score)
    assert set(final['routes'])=={a['key']for a in r[:144]}
    assert final['matched']==144 and final['missing']==[]
    assert not rad[-sum(len(u['lo']) for u in r[144:]):].any()
    score,nearby=compare(r,rad)
    counts=Counter(str(w['radial_mm']) for w in final['routes'].values())
    assigned=Counter()
    for w in final['routes'].values():
        assert w['max_step_mm']<=nominal+.000001
        assert w['max_step_mm']+2*shift<75.
        assigned[str(w['radial_mm'])]+=len(w['indices'])
    stamp={file.name:digest(file)for file in (E/'routes.json',HERE/'controls.json')}
    return dict(design=stamp,full=final,previous=previous,benchmarks=choices,largest_gap_mm=max(
        w['max_step_mm'] for w in final['routes'].values()),radial_counts=dict(counts),
        band_counts=dict(assigned),paired=score,under5=nearby,anchors=False,
        qualified=False,installed=False,release=False)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in ([],['--save'])
    a=allocations()
    txt=json.dumps(a,sort_keys=True,indent=1,allow_nan=False)+'\n'
    f=E/'bands.json'
    if sys.argv[1:]==['--save']:f.write_text(txt)
    assert f.read_text()==txt
    print(a['radial_counts'],a['band_counts'],a['largest_gap_mm'],a['paired'])
    print([w['matched'] for w in a['benchmarks']])
