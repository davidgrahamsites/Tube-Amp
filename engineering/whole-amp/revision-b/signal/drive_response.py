"""Compare gain, drive tone and independent settings against the unmodified signal path."""
from drive_feed import *


def frequencies(x,old,hz):
    delta=20*np.log10(abs(x/old))
    peaks={}
    for n in (20,40,65,100):
        i=np.flatnonzero(hz>=n-.001)
        j=i[np.argmax(abs(delta[i]))]
        peaks[str(n)]=dict(dB=float(delta[j]),Hz=float(hz[j]))
    return peaks


def trial(folder):
    seed=f.base(folder)
    all_settings=list(b.settings())
    assert sum(x['channel']=='dirty' for x,_ in all_settings[:36])==27
    assert sum(x['channel']=='dirty' for x,_ in all_settings[36:])==72
    table=[]
    rows=[]
    profiles={name:b.BUDGETS[name] for name in ('mixed','relaxed')}
    cables={name:''.join(f.network(c,c/2,[f'RV{n}']) for n,c in enumerate(caps,1)) for name,caps in profiles.items()}
    for i,(cfg,pots) in enumerate(all_settings):
        if cfg['channel']!='dirty':continue
        for mode in ('normal','unity'):
            d=f.wired(seed,**cfg,individual=pots,source=mode)
            old=f.wired(seed,**cfg,individual=pots,source=mode,version='native')
            y0,_,ref0,h=f.run(old,extra=True)
            if i<36 and mode=='normal':
                for g,c,m in product((44,47),(100,220,330,470,680,1000),(10,20)):
                    d1=rewrite(d,g,c,m)+cables['relaxed']
                    y,_,ref,h1=f.run(d1,extra=True)
                    assert np.array_equal(h,h1)
                    table.append(dict(setting=i,gain=g,common=c,pF=m,maxima=frequencies(y['low'],y0['low'],h)))
            for label,leads in cables.items():
                for g,c,m in ((44.65,446.5,20),(44.65,493.5,10),(49.35,446.5,20),(49.35,493.5,10)):
                    d1=rewrite(d,g,c,m)+leads
                    y,_,ref,h1=f.run(d1,extra=True)
                    assert np.array_equal(h,h1)
                    deltas={k:frequencies(y[k],y0[k],h) for k in ('low','external_send')}
                    rows.append(dict(setting=i,profile=label,mode=mode,gain=g,common=c,pF=m,
                        before=ref0,after=ref,peaks=deltas,worst_abs_dB=max(abs(v['100']['dB']) for v in deltas.values())))
        print('case',i,flush=True)
    assert len(rows)==99*2*2*4 and len(table)==27*2*6*2
    scores=[]
    for g,c,m in product((44,47),(100,220,330,470,680,1000),(10,20)):
        same=[q for q in table if (q['gain'],q['common'],q['pF'])==(g,c,m)]
        scores.append(dict(gain=g,common=c,pF=m,at_or_above_Hz={n:max(abs(q['maxima'][n]['dB']) for q in same) for n in ('20','40','65','100')}))
    results={}
    for key in cables:
        batch=[q for q in rows if q['profile']==key]
        maximum=max(batch,key=lambda z:z['worst_abs_dB'])
        results[key]=dict(total=len(batch),passed=sum(q['worst_abs_dB']<=1 for q in batch),worst=maximum)
        print(key,results[key]['passed'],maximum['worst_abs_dB'],flush=True)
    (f.OUT/'drive-response.json').write_text(json.dumps(dict(hardware_verified=False,
         method='Use 120 points per decade. Check each grouped control position with the wider profile. Repeat the 47 nF gain and 470 nF common pairs with film limits and independent controls. Use both receiver conditions on the same circuit. Repeat for the installed set. Tests use the same sign of tolerance within each series pair.',
         settings=all_settings,profiles=profiles,scores=scores,nominal=table,summary=results,rows=rows),
         allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':trial(Path(sys.argv[1]))
