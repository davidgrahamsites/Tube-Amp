"""Find allowable changes at the trial sink ports. Keep the hottest case for each junction."""
from pathlib import Path
import sys
import numpy as np
from sink_ports import COEFFS,NAMES,SINK,TABS,values,apply,E,read,dump,hashes

AIR=70.
GOAL=97.
SPARE=[0.,.1,.25,.5,1.]


def root(f,maximum):
    # Locate the first crossing of the internal temperature target.
    a,b=0.,maximum
    grid=np.linspace(a,b,21)
    t=np.array([f(d)-GOAL for d in grid])
    # A sink change can cool the opposite bank slightly before the hottest device changes.
    # Check the pass region for a contiguous interval. Do not assume monotonic peak values.
    assert np.isfinite(t).all()
    assert np.all(np.diff((t>0).astype(int))>=0),t
    if t[0]>0:return {'at_zero':False,'room':None,'above_range':False}
    if t[-1]<0:return {'at_zero':True,'room':float(b),'above_range':True}
    for _ in range(30):
        m=(a+b)/2
        if f(m)>GOAL:b=m
        else:a=m
    assert abs(f(a)-GOAL)<1.e-5
    return {'at_zero':True,'room':float(a),'above_range':False}


def sweep(model,original,nums):
    def temp(coeff,r):
        return apply(model,original,coeff,r)[:,2:]
    trials=[]
    for name,coef in COEFFS.items():
        for r in SPARE:
            ys=temp(coef,r)
            m,n=map(int,np.unravel_index(ys.argmax(),ys.shape))
            trials.append(dict(coefficients=name,extra_K_W=r,peak_C=float(ys[m,n]),device=TABS[n],
                  per_device={k:dict(C=float(y.max()),index=int(nums[y.argmax()])) for k,y in zip(TABS,ys.T,strict=True)},
                  index=int(nums[m]),cases_above=int((ys.max(axis=1)>GOAL).sum()),air_at_goal_C=float(AIR+GOAL-ys[m,n])))
    room={}
    for label in ['target','earlier','mutual','restricted']:
        c=COEFFS[label]
        room[label]=root(lambda d:temp(c,d).max(),2.)
    # Change one independent term at a time. Hold the mutual term or the self terms fixed.
    room['SK624_extra']=root(lambda d:temp((1.+d,2.,.5),0.).max(),1.5)
    room['SK426_extra']=root(lambda d:temp((1.,2.+d,.5),0.).max(),2.)
    room['mutual_extra']=root(lambda d:temp((1.,2.,.5+d),0.).max(),.44)
    return dict(trials=trials,room_K_W=room)


def study(full):
    inputs=[Path(__file__),Path(__file__).with_name('sink_ports.py'),E/'sink-ports.json',E/'regulator-heat.json',E/'fit.json']
    data=read(inputs[2])
    assert not data['hardware_verified'] and not data['release']
    assert read(inputs[3])['limit_C']==GOAL and read(inputs[3])['ambient_C']==AIR
    out={}
    for kind,model in data['models'].items():
        if full and kind in ['target','shielded']:
            file=E/f'thermal-envelope-{kind}-1.json'
            cases=read(file)
            assert cases['condition']==model['settings'] and cases['target_C']==GOAL
            assert len(cases['cases'])==464
            inputs.append(file)
            bands={'all':[], '120 V tap':[], '220 V tap':[], '220 V line':[]}
            for row in cases['cases']:
                v=[row['sink_C'][name] for name in SINK]+[row['j_C'][name] for name in TABS]
                pair=row['index'],v
                bands['all'].append(pair)
                bands['120 V tap' if row['line_V']<150 else '220 V tap'].append(pair)
                if row['line_V']==220:bands['220 V line'].append(pair)
            assert max(abs(np.array(bands['all'][102][1])-model['nodes_C']))<.0002
        else:
            bands={'case 102':[(102,model['nodes_C'])]}
        for name,items in bands.items():
            nums,base=zip(*items,strict=True)
            x=np.array(base)
            result=sweep(model,x,nums)
            first=result['trials'][0]
            print('sink_limits.py',kind,name,round(first['peak_C'],4),first['device'],first['index'],
                    result['room_K_W']['target']['room'],flush=True)
            out.setdefault(kind,{})[name]=dict(cases=len(items),**result)
    record=dict(inputs=hashes(inputs),air_C=AIR,goal_C=GOAL,transfer=COEFFS,full=full,sets=out,
       scope='Change only the four joint resistances or the two-sink matrix. Extra contact resistance applies to all four at once. The three extra sink terms change individually in separate trials. Do not sum headroom. No thermal margins for other parts are implied.',
       hardware_verified=False,release=False)
    if full:
        dump(E/'sink-limits.json',record)
    else:
        dump(Path(sys.argv[2])/'trial-sink-limits.json',record)


if __name__=='__main__':study('--sample' not in sys.argv)
