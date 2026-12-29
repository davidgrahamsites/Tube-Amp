"""Recheck each drive-control fault with the tube stages and a real divider load."""
from drive_faults import *
from collections import Counter


def survey():
    for amended in (False,True):
        for pair in LEVELS:
            for active in (False,True):
                for fault in [None,*(SPLIT if amended else ORIGINAL)]:
                    for cold in (False,True):
                        yield dict(knobs=pair,active=active,fault=fault,new=amended,cold=cold,
                            early=f.panel.RAIL if cold else f.panel.LIVE,pre=f.panel.RAIL,
                            step=.001 if cold else .00016,end=12. if cold else 2.001)
    for pair in LEVELS[0:2]:
        for fault,leg,rise in product(('C8a','C8b','Cdba','Cdbb'),('single','both'),(.1e-6,10e-6)):
            yield dict(knobs=pair,leg=leg,fault=fault,rise=rise,leak=1.e10,pre=267.11,early=237.11,end=2.001,
                       gain=49.35,common=493.5,mid=20)


def run(folder):
    seed=f.base(folder)
    rows=[]
    settings=list(survey())
    for counter,case in enumerate(settings):
        digest=sha256((seed+str(case)+Path(__file__).read_text()+Path(df.__file__).read_text()+Path(sys.modules['drive_faults'].__file__).read_text()).encode()).hexdigest()
        tmp=folder/('drive-test-'+digest+'.json')
        if tmp.exists():q=json.loads(tmp.read_text())
        else:
            print(counter,len(settings),case,flush=True)
            q=simulate(seed,**case)
            tmp.write_text(json.dumps(q,allow_nan=False))
        rows.append(q)
    counts=Counter(x['deck'] for x in rows)
    # The same opening load can describe an inactive channel at a repeated setting.
    def seg(q,var):return max(x[var] for x in q['tracks'].values())
    names={'absolute':lambda q:q['peak_V'],'held':lambda q:q['end_V'],
           'track':lambda q:seg(q,'peak_W'),'energy':lambda q:seg(q,'energy_J'),
           'grid':lambda q:q['grid_peak_V'],'peak_A':lambda q:seg(q,'peak_A'),
           'dc_W':lambda q:seg(q,'last_W'),'buffer':lambda q:q['postbuffer_V']}
    result={}
    indices=set()
    for new,cold in product((False,True),repeat=2):
        take=[i for i,q in enumerate(rows) if q['split']==new and q['cold']==cold]
        bykey={}
        for key,op in names.items():
            index=max(take,key=lambda i:op(rows[i]))
            indices.add(index)
            bykey[key]=dict(value=op(rows[index]),case=index)
        group=('pair' if new else 'original')+('_cold' if cold else '_warm')
        result[group]=dict(n=len(take),extremes=bykey)
        print(group,bykey,flush=True)
    check=[]
    for i in sorted(indices):
        x=rows[i]
        trial=settings[i].copy()
        if not x['cold']:
            trial.update(step=.00005,end=15.001)
            r=simulate(seed,**trial)
            trial.update(step=1.e-6,end=max(.026,min(.12,x['when_s']+.011)))
        else:
            r=None
            trial.update(step=.0001)
        q=simulate(seed,**trial)
        check.append(dict(case=i,extended=r,refined=q,
            max_change_V=abs(max(q['peak_V'],r['peak_V'] if r else 0)-x['peak_V'])))
        print('refined',i,check[-1]['max_change_V'],flush=True)
    out=dict(hardware_verified=False,source='Generic 12AX7 model. Same 9.9 Mohm and 110.5 kohm divider, 100 nF output coupling and 1.18 Mohm load. Cold cases remove tube conduction and apply the guard step. No simultaneous faults. Track and grid extremes are separate. Bias outside the tube model fit is a warning. The 10 ohm transition is a stimulus, not an arc model.',
             levels='RV4 through RV8. Use the original drawing convention. An RV7 setting of 1 means 1 ohm to ground.',
             summary=result,unique=len(counts),rows=rows,checks=check)
    (f.OUT/'drive-faults.json').write_text(json.dumps(out,allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
