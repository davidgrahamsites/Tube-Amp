"""Check the two limits of the guaranteed RV901 span against the actual K deck."""
import sys,json,math
from circuit import k,E,PARENT,net
from recipes import get


def cold(p,case,cg,w,gdb,err):
    base=net(p,case,'fit',w,cg)
    # e=+1 gives the lowest amplifier gain. Leave w in ohms.
    low=k.RG*(1+err)+w
    high=k.RF*(1-err)
    base=k.replace(k.replace(base,'RLOW1',low),'RLOW2',high)
    for leg,sgn in [('p',1),('n',-1)]:
        first=f'Bsrc{leg} src{leg} 0 V=7.5+'
        prev,=[v for v in base.splitlines() if v.startswith(first)]
        assert prev==first+f'({5*sgn})*v(k_LINP,k_LINN)'
        scale=sgn*10**(gdb/20)/2
        base=base.replace(prev,first+f'({scale:.16g})*v(k_LINP,k_LINN)')
    deck=k.variant(base,12500,'active')
    a,_=k.sweep(deck,True)
    return float(abs(a['fx_return'][0])*0.1/math.sqrt(2)),k.fingerprint(deck)


def span():
    path=PARENT.parents[1]/'revision-b/evidence/wiper-range.json'
    info=k.read(path)
    eps=info['combined_fixed_tolerance']
    end=info['reserved_at_each_end_ohm']
    extent=info['guaranteed_fraction']*5000-end
    assert abs(end-110.6)<.01 and abs(extent-4359.4)<.01 and abs(eps-.0025)<1e-9
    rows=[]
    for tag in ('center','lower','upper'):
        p,cf,cg=get(tag)
        for name in k.ENDPOINTS:
            for g in (19,21):
                for err in (-eps,eps):
                    # Test both stops explicitly, not approximate gain alone.
                    a,ha=cold(p,name,cg,end,g,err)
                    b,hb=cold(p,name,cg,extent,g,err)
                    assert a>b>0
                    ok=bool(a>=k.TARGET>=b)
                    w=1300.
                    if ok:
                        for _ in range(6):
                            y,hy=cold(p,name,cg,w,g,err)
                            if abs(y-k.TARGET)<1e-6:
                                break
                            high=k.RF*(1-err)
                            r=k.RG*(1+err)
                            w=high/((1+high/(r+w))*k.TARGET/y-1)-r
                        assert end<=w<=extent and abs(y-k.TARGET)<1e-6
                    rows.append(dict(label=tag,case=name,bridge_dB=g,ground_error=err,
                            small_stop_Vrms=a,large_stop_Vrms=b,wiper_ohm=w if ok else None,
                            low_clearance_ohm=w-end if ok else None, high_clearance_ohm=extent-w if ok else None,
                            fit_Vrms=y if ok else None, passed=ok,
                            decks=[ha,hb,hy if ok else None]))
        section=rows[-8:]
        print(tag,sum(x['passed'] for x in section),'of 8', [round(x['wiper_ohm'] or 0,2) for x in section],flush=True)
    return dict(rows=rows,source=k.sha(path),span_ohm=[end,extent],
                fixed_tolerance=eps,target_Vrms=k.TARGET,release=False,hardware_verified=False)


if __name__=='__main__':
    assert __debug__
    out=E/'travel.json'
    out.write_text(json.dumps(span(),indent=1,allow_nan=False)+'\n')
