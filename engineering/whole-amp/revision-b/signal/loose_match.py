"""Test distinct loose windings at one indicated gain. Use the same two capacitor values."""
import json
from pathlib import Path
import sys
from hashlib import sha256
from math import degrees
from cmath import phase
import loose_options as ac
import trim_centered as center
from trim_centered import ft,rm
from loose_options import E,FREQ


def match(extra,goal):
    """Find one interior leakage value by bisection in the existing 5 to 15 uH range."""
    def error(value):
        return abs(ac.by_hand(1000,value,extra)[3])-goal
    left,right=5.e-6,15.e-6
    assert error(left)<0<error(right)
    for _ in range(50):
        mid=.5*(left+right)
        if error(mid)>0:right=mid
        else:left=mid
    l=round(1.e6*(left+right)/2,9)*1.e-6
    if extra==0:assert abs(l-1.e-5)<1.e-14
    assert abs(error(l))<1.e-11
    first,second=[ac.solve(ac.circuit(l,extra,tips)) for tips in (False,True)]
    points={}
    for f in FREQ:
        g=ac.by_hand(f,l,extra)[3]
        other=second[f][1]/first[f][0]
        assert abs(g-other)<1.e-8,(extra,f,g,other,abs(g-other))
        points[str(f)]=dict(gain=abs(g),angle_deg=degrees(phase(g)),complex_error=abs(g-other))
    return dict(leak_H=l,high_pF=extra,points=points)


def mixed(folder,data,base,old,n):
    """The original low drive can now land near the high limit. Check both limits."""
    scenario=data['scenario']
    inputs={**scenario['adjust'],**old['inputs']}
    corner=old['corner']
    first,leg,level=rm.make(base,corner['before'],20,inputs)
    trim=leg-rm.FIXED
    assert abs(level-rm.TARGET)<5.e-5 and 110.6<trim<5000*(1-.106)-110.6
    sign={'low':-1,'high':1}[old['direction']]
    rg=rm.FIXED*(1-ft.THIN*sign)+trim*(1-ft.TRACK*sign)
    rf=old['RF_ohm']
    assert rf==rm.RF*(1+sign*ft.THIN)
    after=base
    for ref,value in {**dict(zip(rm.PARTS,corner['after'],strict=True)),**inputs}.items():
        after=rm.replace(after,ref,value)
    after=rm.replace(rm.trial.set_gain(after,rg,old['bridge_db']),'RLOW2',rf)
    result=center.joint.waveform(folder,after,dict(scenario,hz=20000,group='same wiper'),n)
    amplitude=result['JR1']['fundamental_Vpk']
    lo,hi=result['window_Vpk']
    assert abs(result['signed_margin_V']-min(amplitude-lo,hi-amplitude))<1.e-7
    return dict(plan=old['plan'],hz=20000,direction=old['direction'],corner=corner,inputs=inputs,
        leg_ohm=leg,trim_ohm=trim,fitted_Vrms=level,RF_ohm=rf,RG_ohm=rg,bridge_db=old['bridge_db'],
        start_hash=rm.fixture_hash(first),after_hash=rm.fixture_hash(after),result=result)


def margins(item,baseline,folder,only=None):
    """Use saved nominal controls and solve the two mixed cases with the same trim procedure."""
    extra=item['high_pF']
    if extra:
        data,base=ft.fixture(folder,{500:32,1000:33}[extra])
        assert data['scenario']['high_pF']==extra
        data['scenario']['adjust']={'Lleak':item['leak_H']}
        base=center.bridge(base,20,1.e10)
        assert base.splitlines().count(f'Cport port 0 {extra}p')==1
    records=[]
    for edge,side in enumerate(('low','high')):
        if only is not None and only!=edge:continue
        saved=[x for x in baseline['rows'] if x['hz']==20000 and x['plan']=='tight' and x['direction']==side]
        assert len(saved)==2
        saved.sort(key=lambda v:v['result']['steps'])
        for v,n in zip(saved,(1200,2400),strict=True):
            assert v['result']['steps']==n and v['bridge_db']==(19.9 if side=='low' else 20.1)
            if extra:
                row=mixed(folder,data,base,v,n)
                assert row['inputs']['Lleak']==item['leak_H'] and row['inputs']!=v['inputs']
                assert {k:x for k,x in row['inputs'].items() if k!='Lleak'}==v['inputs']
            else:row=v
            r=row['result']
            f=r['JR1']['fundamental_Vpk']
            a,b=r['window_Vpk']
            assert abs(min(f-a,b-f)-r['signed_margin_V'])<1.e-8
            print('loose_match.py',extra,side,n,f,r['signed_margin_V'],flush=True)
            records.append(row)
        x,y=records[-2:]
        assert x['after_hash']==y['after_hash'] and x['leg_ohm']==y['leg_ohm']
        assert (x['result']['signed_margin_V']>=0)==(y['result']['signed_margin_V']>=0)
    return records


def run(folder):
    options=json.loads((E/'loose-options.json').read_text())
    assert options==ac.collect()
    goal=options['rows'][0]['points']['1000']['indicated_VV']
    baseline=json.loads((E/'trim-centered.json').read_text())
    assert baseline['timing_pair_F']==[center.C_FB,center.C_G] and not baseline['release']
    # Finish all linear references before any full-circuit initialization changes the solver options.
    matched=[match(c,goal) for c in (0,500,1000)]
    rows=[]
    for row in matched:
        cases=margins(row,baseline,folder)
        delta=max(abs(cases[k]['result']['signed_margin_V']-cases[k+1]['result']['signed_margin_V']) for k in (0,2))
        row.update(cases=cases,step_change_V=delta)
        rows.append(row)
    refs=[Path(p.__file__) for p in (ac,ft,rm,center,center.joint,center.joint.ol)]
    refs.extend([Path(__file__),E/'loose-options.json',E/'trim-centered.json',E/'joint-lc-32.json',E/'joint-lc-33.json'])
    return dict(release=False,hardware_verified=False,automatic_selection=False,
        goal_VV=goal,rows=rows,hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in refs},
        scope='Three linear windings with identical loaded 1 kHz gain magnitude at the stated source setting. Complex AC results describe the model only. Compare a 1470 pF and 820 pF filter in the separate complete return fixture. Retain the nominal four earlier controls. Each mixed case uses its own original trim through drift. No real winding selection or new instrument procedure.')


if __name__=='__main__':
    if __debug__ and sys.argv[2]=='--solve':
        extra,edge=map(int,sys.argv[3:])
        assert extra in (500,1000) and edge in (0,1)
        goal=ac.collect()['rows'][0]['points']['1000']['indicated_VV']
        saved=json.loads((E/'trim-centered.json').read_text())
        margins(match(extra,goal),saved,Path(sys.argv[1]),edge)
        raise SystemExit(0)
    assert __debug__ and sys.argv[2] in ('--write','--check')
    doc=run(Path(sys.argv[1]))
    file=E/'loose-match.json'
    raw=json.dumps(doc,allow_nan=False,indent=1)+'\n'
    if sys.argv[2]=='--write':file.write_text(raw)
    assert file.read_text()==raw
    print(len(doc['rows']),max(r['step_change_V'] for r in doc['rows']))
