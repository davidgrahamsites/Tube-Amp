"""Compare vertical tube and socket envelopes under the proposed shelf. No hole pattern."""
from itertools import product
from pathlib import Path
import json
import math
import numpy as np
from cabinet_data import E
from envelopes import block,speaker_gap,boxes

# Envelope gauges only. Neither tube is a qualified drawing for a received sample.
# The small socket flange pitch, both retainers, wiring and hand space are unknown.
GAUGE={'EL34':(50,36,97,2),'12AX7':(22,22,57,4)}


def check(trial,key,back,pull,clear=5):
    x,z,r,y0,y1=trial['speaker']
    dims=GAUGE[key]
    w,d,h,count=dims
    # One-mm pitch. The bracket itself is outside this test.
    xx=np.arange(14,454-w+1)
    yy=np.arange(clear,back-d+1)
    a,b=np.meshgrid(xx,yy)
    z1=295
    c=z1-h-pull
    def fail(lo,hi,start,end):
        return np.maximum(0,np.maximum(lo-end,start-hi))
    dx=fail(a,a+w,x,x)
    dz=fail(c,z1,z,z)
    dr=np.maximum(0,np.hypot(dx,dz)-r)
    dy=fail(b,b+d,y0,y1)
    gap=np.hypot(dr,dy)
    parts={k:v for k,v in trial['tuned']['solid'].items() if k!='tray'}
    for p,q,t,u,v,j in parts.values():
        g=np.sqrt(fail(a,a+w,p,u)**2+fail(b,b+d,q,v)**2+fail(c,z1,t,j)**2)
        gap=np.minimum(g,gap)
    # With a uniform depth, greedy earliest finish maximizes the count of equal-width intervals.
    best=0
    for row in gap:
        n=0
        end=-1
        for k in np.flatnonzero(row>=clear-1e-9):
            if k>=end:
                end=k+w+clear
                n+=1
        best=max(best,n)
    # Check both equations at sampled grid points with the scalar collision model.
    for i,j in product(range(0,len(yy),17),range(0,len(xx),19)):
        body=block((int(xx[j]),int(yy[i]),c),(w,d,h+pull))
        g=min(speaker_gap(body,trial['speaker']),*(boxes(body,p) for p in parts.values()))
        assert math.isclose(gap[i,j],max(0,g),abs_tol=1e-7)
    allowed={int(y)+d//2:xx[row>=clear-1e-9] for y,row in zip(yy,gap,strict=True)}
    return dict(key=key,rear_extent=back,pull=pull,inside_only=back==133,wanted=count,
        positions=int(gap.size),valid=int(np.sum(gap>=clear-1e-9)),
        best_count_in_one_row=best,spare=best-count,peak_gap=float(gap.max())),allowed


def mixed(xset,clear=5):
    # Fix the Y axis of the two gauge families. Never mix the electrical groups.
    large,small=(xset[k] for k in ('EL34','12AX7'))
    ya=sorted(set(large)&set(small))
    count={}
    for order in ('LLSSSS','SSSSLL'):
        feasible=[]
        for y in ya:
            x=0
            for key in order:
                choices=large[y] if key=='L' else small[y]
                w=50 if key=='L' else 22
                j=int(np.searchsorted(choices,x))
                if j>=len(choices):break
                x=int(choices[j])+w+clear
            else:feasible.append(y)
        count[order]=feasible
    return count


def run():
    s=json.loads((E/'cabinet.json').read_text())['speakers']
    result={}
    mix={}
    for name,trial in s.items():
        rows=[]
        mix[name]=[]
        for back,pull in product((133,150),(0,20)):
            xset={}
            for key in GAUGE:
                row,xset[key]=check(trial,key,back,pull)
                rows.append(row)
            mix[name].append(dict(back=back,pull=pull,axes=mixed(xset)))
        result[name]=rows
        print(name,[(r['best_count_in_one_row'],r['valid']) for r in rows],
              [(len(t['axes']['LLSSSS']),len(t['axes']['SSSSLL'])) for t in mix[name]])
    assert sum(x['positions'] for y in result.values() for x in y)>700000
    assert all(v['valid']==0 for rows in result.values() for v in rows if v['key']=='EL34' and v['inside_only'])
    assert all(not any(t['axes'].values()) for rows in mix.values() for t in rows if t['back']==133)
    out=dict(hardware_verified=False,drill_release=False,reference_envelopes_mm=GAUGE,
        method='Test vertical rectangular envelopes at 1 mm pitch. Reserve 5 mm from the other solids. Tube axis vertical, pin end up, from the 295 mm plane. Limit to 14 to 454 mm across. Stop at the 133 mm tray rear edge or allow a hypothetical bracket to 150 mm. Include zero or 20 mm of downward removal. Try the two groups in both orders. The list gives feasible common Y centers, not mounting instructions.',
        limitations='Keep the individual row counts separate. No rail thickness, terminals, lead dress, shields, retainer or thermal check. The 5 mm model gap is not a temperature or electrical clearance. Exclude the tray-to-speaker clash from this separate comparison.',
        results=result,mixed=mix)
    (E/'tube-fit.json').write_text(json.dumps(out,indent=1)+'\n')


if __name__=='__main__':run()
