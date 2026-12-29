"""Collect conservative lower bounds. Reject every open space or wiring conflict."""
from routes import load,HEAT,LOOM,HERE,read
from sources import digest
from walls import objects,check
from shape_check import outward,returns
from apart import analyze
from branches import check as covers
from itertools import combinations
from collections import Counter
import math


def family(r):
    g=r['group']
    if g=='line' or r['key']=='AC':return 'line'
    if g in ('hv','ht','tube'):return 'hot'
    if g in ('grid','quiet','tone'):return 'quiet'
    return 'other'


def equipment(p,table,cfg,term):
    obstacles=list(objects(cfg,p,term))
    out={}
    for r in table[:144]:
        key=r['key']
        assert r['bound']>=r['need'],key
        gaps,tangent=check(r,p['size'],obstacles)
        case=min(gaps,key=gaps.get)
        assert gaps[case]>0 and tangent>0,(key,case,gaps[case])
        checks=outward(r)
        assert min(v[0] for v in checks)>0 and min(v[1] for v in checks)>r['r']+1,(key,checks)
        distant=returns(r)
        row=dict(group=r['group'],leads=r['leads'],ends=r['sides'],outside_mm=2*r['r']-1,
            lower_mm=float(r['lo'].sum()),upper_mm=float(r['hi'].sum()),
            bend_mm=r['bound'],need_mm=r['need'],near=case,min_mm=float(gaps[case]),
            near_exit_cosine=tangent,exits=checks,self_pairs=distant,
            tight={k:float(v)for k,v in gaps.items()if v<5.})
        out[key]=row
    assert len(out)==144
    return out,len(obstacles)


def compare(table,thick=None):
    a=analyze(table,5.5,thick=thick)
    close=[]
    line=[]
    audio=[]
    priority=Counter()
    worst=20.
    for i,j in combinations(range(len(table)),2):
        if i>=144:continue
        lhs,rhs=table[i],table[j]
        gap=float(a[i,j])
        assert gap>0,(lhs['key'],rhs['key'],gap)
        worst=min(worst,gap)
        x,y=sorted([family(lhs),family(rhs)])
        row=dict(first=lhs['key'],second=rhs['key'],group=x+' / '+y,lower_mm=gap)
        if (x=='line')!=(y=='line'):line.append(row)
        if x=='hot'and y=='quiet':audio.append(row)
        if gap<5.:
            close.append(row)
            priority[row['group']]+=1
    # The fixed positive and return wires share a clamp. Prove these in
    # raceways.py with one motion, never as two independently free leads.
    fit=read(LOOM.parent/'evidence/fit.json')
    assert fit['trunks']['DC_common_support']
    assert fit['design']['trunks.json']==digest(LOOM.parent/'trunks.json')
    common=0
    fixed=0
    for i,j in combinations(range(144,152),2):
        names={table[i]['key'],table[j]['key']}
        if names=={'DC1','DC2'}:
            common=float(a[i,j])
            assert common<0 and fit['trunks']['DC_centers_min']>=4.5
        else:
            assert a[i,j]>=5.,(names,a[i,j])
            fixed+=1
    def low(r):return r['lower_mm']
    assert len(line)==2169 and min(map(low,line))>=5.
    assert fixed==27 and common<0
    assert len(audio)==(32+4+7)*(8+9+5) and min(map(low,audio))>=5.
    return dict(tested=math.comb(152,2)-28,near=len(close),by_class=dict(priority),
        worst=worst,closest_mains=min(line,key=low),mains=len(line),audio=len(audio),
        audio_near=sum(low(r)<5 for r in audio),audio_worst=min(audio,key=low),
        fixed_pass=fixed,DC_if_independent_mm=common),sorted(close,key=low)


def audit(pitch=.55):
    cfg,p,t,table=load(pitch)
    assert len(table)==152 and p['size']==[467,155,383]
    report,obs=equipment(p,table,cfg,t)
    result,close=compare(table)
    old=read(LOOM.parent/'evidence/fit.json')
    for name,h in old['design'].items():assert digest(LOOM.parent/name)==h
    info=dict(shell=p['size'],step_limit_mm=pitch,flexible=report,paired=result,
        cylinders_and_boxes=obs,spans=sum(len(r['lo'])for r in table),
        total_upper_mm=float(sum(r['hi'].sum()for r in table)),
        group_counts=dict(Counter(r['group']for r in table)),heater_links=HEAT,
        minimum_body_mm=min(r['min_mm']for r in report.values()),
        minimum_bend_ratio=min(r['bend_mm']/r['need_mm']for r in report.values()),
        split_checks=covers(p,table),supports_verified=False,insulation_verified=False,
        installed=False,release=False,files={f.name:digest(f) for f in
            (HERE/'controls.json',LOOM/'evidence/branches.json',LOOM.parent/'evidence/fit.json')})
    return info,close
