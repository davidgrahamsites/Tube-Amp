"""Compare each cold fit and the same wiper after drift under all six controls."""
import json,sys
from circuit import k, REF, E, net, trim_at
from recipes import get
import numpy as np


def compare(label):
    p,cf,cg=get(label)
    mask=(k.GRID>=80)&(k.GRID<=5000)
    picks=np.searchsorted(k.GRID,k.POINTS)
    out=[]
    assert len(REF['rows'])==6 and all(k.GRID[picks]==k.POINTS)
    for case in k.ENDPOINTS:
        t=trim_at(p,case,cg,cf)
        for stage in ('fit','held'):
            d=net(p,case,stage,t,cg,cf)
            for orig in REF['rows']:
                prs=orig['presence_ohm']
                state=orig['state']
                deck=k.variant(d,prs,state)
                wave,_=k.sweep(deck)
                before=np.array(orig['ratio'][0])+1j*np.array(orig['ratio'][1])
                diff=20*np.log10(abs(wave['fx_return']/wave['tip']/before))
                which=int(np.argmax(abs(diff)*mask))
                cal=float(abs(wave['fx_return'][picks[1]])*.1/np.sqrt(2))
                if prs==12500 and state=='active' and stage=='fit':
                    assert abs(cal-k.TARGET)<1e-6
                out.append(dict(label=label,case=case,stage=stage,trim_ohm=t,mode=state,presence_ohm=prs,
                    JR1_1k_Vrms=cal,worst_Hz=int(k.GRID[which]),worst_dB=float(diff[which]),
                    sample_dB=diff[picks].tolist(),pass_band=bool(abs(diff[which])<=.5),
                    deck=k.fingerprint(deck)))
            print(label,case,stage,'trim',round(t,2),'band max',max(abs(r['worst_dB']) for r in out[-6:]),flush=True)
    assert len(out)==24
    return dict(p=p,cf=cf,cg=cg,points_Hz=k.POINTS,grid_count=len(k.GRID),
                band_points=int(mask.sum()),rows=out,hardware_verified=False,release=False)


if __name__=='__main__':
    assert __debug__
    for tag in sys.argv[1:]:
        (E/(tag+'-ac.json')).write_text(json.dumps(compare(tag),allow_nan=False,indent=1)+'\n')
