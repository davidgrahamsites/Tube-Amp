"""Compare loaded JR1 with the former direct PA340 path under the same controls."""
from loaded import *


def calculate():
    original=E/'original.json'
    ref=read(original)
    assert np.array_equal(ref['Hz'],GRID)
    assert all(sha(WHOLE/name)==value for name,value in ref['files'].items())
    data=board()
    sample=np.searchsorted(GRID,POINTS)
    rows=[]
    included=[]
    for m in range(2):
        _,meta,digest=source(m)
        included.append(dict(sha256=digest,transient=meta['fixture'],fit=meta['fit'],request=meta['request']))
    for name in ('nominal',*ENDPOINTS):
        t,level=calibrate(data,name)
        for stage in (['fit'] if name=='nominal' else ['fit','held']):
            d=fixture(data,name,stage,t)
            for r in ref['rows']:
                mode=r['state']
                presence=r['presence_ohm']
                net=variant(d,presence,mode)
                wave,dc=sweep(net)
                mid=wave['fx_return']/wave['tip']
                before=np.array(r['ratio'][0])+1j*np.array(r['ratio'][1])
                db=20*np.log10(abs(mid/before))
                points={k:abs(x[sample]/wave['tip'][sample]).tolist() for k,x in wave.items()}
                change={k:(20*np.log10(np.array(points[k])/r['at_points'][k])).tolist()
                        for k in ('mix_out','tank_A','pi_g1','speaker','fx_return')}
                assert max(abs(np.array(change['fx_return'])-db[sample]))<1.e-9
                bands={}
                for ceiling in (5000,10000,20000):
                    select=(GRID>=80)&(GRID<=ceiling)
                    x=abs(db)*select
                    where=int(np.argmax(x))
                    bands[str(ceiling)]=dict(dB=float(db[where]),Hz=int(GRID[where]))
                rec=dict(case=name,condition=stage,trim_ohm=t,fit_Vrms=level,
                     presence_ohm=presence,state=mode,deck=fingerprint(net),dc=dc,
                     at_points=points,delta_dB=change,
                     delta_deg=np.angle((mid/before)[sample],deg=True).tolist(),
                     JR1_at_100mVpk_Vrms=float(abs(wave['fx_return'][sample[1]])*.1/np.sqrt(2)),
                     worst=bands,graph_dB=np.round(db[::10],7).tolist())
                if stage=='fit' and mode=='active' and presence==12500:
                    assert abs(rec['JR1_at_100mVpk_Vrms']-TARGET)<.00001
                if presence==12500 and mode=='active':
                    alt=variant(fixture(data,name,stage,t,version='H'),presence,mode)
                    hcase,_=sweep(alt)
                    diff=mid/(hcase['fx_return']/hcase['tip'])
                    rec['H_control']=dict(deck=fingerprint(alt),max_dB=float(max(abs(20*np.log10(abs(diff))))),
                          max_deg=float(max(abs(np.angle(diff,deg=True)))))
                    print(name,stage,round(t,2),np.round(change['fx_return'],4),rec['H_control']['max_dB'],flush=True)
                rows.append(rec)
    return dict(report([Path(__file__),HERE/'loaded.py',MAIN,REVERB,F,bind.OUT,original]),
                board=data[2],prior=included,target_Vrms=TARGET,points_Hz=POINTS,
                graph_Hz=GRID[::10].tolist(),rows=rows)


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--check'],['--save'])
    store('tone',calculate())

