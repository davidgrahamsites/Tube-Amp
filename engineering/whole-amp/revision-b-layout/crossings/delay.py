"""Replay the saved press and release cases with a three-arm DB_CH copper network."""
import json
import math
import sys
from pathlib import Path
import board
import switch_copper as copper
import button_loss as pair
sys.path.insert(0,str(board.W/'revision-b/control'))
import commands

ROOT=board.HERE/'evidence'
OUT=ROOT/'delay.json'


def mark():
    items=[Path(p.__file__)for p in (commands,copper,pair)]
    return {str(p.relative_to(board.W)):board.digest(p)for p in
            items+[Path(__file__),commands.CHECKS,pair.REPORT]}


def crossing(case,source=0.,capacitor=0.,input=0.):
    # Eliminate the copper junction. Rates are the two positive roots in exp(-rate*t).
    a=case['thevenin_ohm']+source
    b=case['Rseries_ohm']+input
    c=capacitor
    f,g=case['C_F'],case['Cinput_F']
    leak=case['leak_A']
    first=case['initial_V']-leak*(source+input)
    last=case['final_V']-leak*(source+input)
    rail=last+leak*(a+b)
    cap=first+leak*b
    prod=a*b+b*c+c*a
    total=(a+b)/(prod*f)+(c+a)/(prod*g)
    determinant=1/(prod*f*g)
    fast=.5*(total+math.sqrt(total*total-4*determinant))
    slow=determinant/fast
    slope=((c*(rail-first)+a*(cap-first))/prod-leak)/g
    k=-(slope+slow*(first-last))/(fast-slow)
    def at(t):
        return last+k*math.exp(-fast*t)+(first-last-k)*math.exp(-slow*t)
    threshold=case['threshold_V']
    assert (at(0)-threshold)*(at(.2)-threshold)<0
    return commands.root(at,0.,.2,threshold)


def compare(records,data):
    old=data['current']['branch_ohm']
    new=data['one_via']['branch_ohm']
    samples=[]
    for i,q in enumerate(records):
        pre=crossing(q,**old)
        post=crossing(q,**new)
        samples.append(dict(row=i,current_s=pre,one_via_s=post,change_s=post-pre))
    details={}
    for state in ('press','release'):
        test=[t for t in samples if records[t['row']]['action']==state]
        high=max(test,key=lambda t:abs(t['change_s']))
        details[state]=dict(count=len(test),min_s=min(q['change_s']for q in test),
                 max_s=max(q['change_s']for q in test),worst=high,inputs=records[high['row']])
    return details


def compute():
    arr=board.read(commands.CHECKS)['timing_cases_data']
    assert len(arr)==1536
    err=max(abs(crossing(q)-q['after_s'])for q in arr)
    replay=max(abs(abs(crossing(q)-q['after_s'])-commands.replay(q))for q in arr)
    assert err<1.e-8 and replay<1.e-12
    tests=list(copper.extract())
    for item in tests:
        item['timing']=compare(arr,item)
        print('delay.py',item['grid_mm'],[(k,v['min_s'],v['max_s'])for k,v in item['timing'].items()])
    return dict(source=mark(),revision=pair.check()['revision'],tests=tests,
      definitions='One node per contact. Order C301.1, R303.2, R304.1. Set branch estimates below 10 nOhm in magnitude to zero. Positive timing changes mean later threshold crossings.',
      baseline_error_s=err,replay_error_s=replay,cases=len(arr),bisection_s=.2/2**40,release=False,hardware_verified=False)


def check():
    z=board.read(OUT)
    assert z['source']==mark()and z['revision']==pair.check()['revision']
    assert not z['hardware_verified']and not z['release']
    assert len(z['tests'])==3 and z['cases']==1536
    return z


if __name__=='__main__':
    if '--run'in sys.argv:
        OUT.write_text(json.dumps(compute(),indent=1,sort_keys=True,allow_nan=False)+'\n')
    check()
