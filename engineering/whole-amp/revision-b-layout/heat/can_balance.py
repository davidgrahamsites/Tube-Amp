"""Resolve two lead paths and two case paths with a measured numerical board response."""
from itertools import product
import numpy as np
import can_limits as base
from can_limits import model,load,LEAK,BASE,LIMIT,ICHECK

FORMS=(BASE,LEAK)
MODES=tuple(product(model.ESR.values(),load.SPLIT,load.RLEAD,load.AIR,FORMS))


def terms(doc,signal):
    r=doc['response']
    z=model.inputs(signal)
    parts=[doc['devices'][k]for k in model.CANS]
    w=np.array([v['W']for v in parts])
    amps=np.array([v['A']for v in parts])
    leak=np.array([v['inputs']['leakage_W']for v in parts])
    rise=np.array(r['start_C'][:2])-r['air_C']
    theta=np.array(r['land_matrix_K_W'])
    pad0=w*r['share']
    assert 0.<z['terminal_mean_V']<600. and 0.<z['terminal_rms_A']<1.
    assert max(abs(leak-z['leakage_W']))<1.e-9
    assert max(abs(leak-z['terminal_rms_V']**2*ICHECK/600))<1.e-9
    assert max(abs(amps-z['terminal_rms_A']))<1.e-10 and max(abs(w-leak-.5*amps**2))<1.e-10
    assert min(rise-theta@pad0)>0. and r['air_C']==70.
    assert np.max(abs(theta-theta.T))<1.e-5 and np.linalg.eigvalsh(theta)[0]>0.
    assert r['refs'][:2]==list(model.CANS) and np.all(theta>0.)
    return dict(initial_C=np.array(r['start_C']),theta=theta,surface_W_K=model.G,air=r['air_C'],
         load_W=w,leak_W=leak,total_A=float(amps.sum()),Vmean=z['terminal_mean_V'],Vrms=z['terminal_rms_V'],
         test_W=ICHECK*z['terminal_mean_V'],initial_K=rise,pad0=pad0,transfer=np.array(r['response_K_W']))


def solve(x,esr,share,lead,amount,rule):
    g=amount*x['surface_W_K']
    each=x['total_A']*np.array([share,1.-share])
    ripple=esr*each**2
    leak=x['leak_W'] if rule==BASE else np.repeat(x['test_W'],2)
    heat=leak+ripple
    pad,body,q=model.solve(x['initial_K'],x['pad0'],x['theta'],heat,lead,g)
    reached=x['initial_C']+x['transfer']@(q-x['pad0'])
    assert np.max(abs(pad+x['air']-reached[:2]))<1.e-7
    # Independent response in case coordinates. Calculate the maximum constant ESR
    # consistent with this surface comparison for the same split and leakage trial.
    a=x['theta']+lead*np.eye(2)
    empty=x['initial_K']-x['theta']@x['pad0']
    response=np.linalg.inv(np.eye(2)+g*a)
    constant=x['air']+response@(empty+a@leak)
    slope=response@a@(each**2)
    assert min(slope)>0.
    corner=float(min((LIMIT-constant)/slope))
    assert abs(max(constant+slope*corner)-LIMIT)<1.e-7
    error=max(abs(body+x['air']-constant-slope*esr))
    balance=max(abs(heat-q-g*body))
    assert error<1.e-7 and balance<1.e-9
    return dict(case_C=body+x['air'],terminal_C=reached,pad_W=q,air_W=g*body,heat_W=heat,
              ripple_W=ripple,leak_W=leak,arms=each,esr_limit=corner,residual_W=float(balance),check_K=float(error))


def area(x,rule):
    # Use coupled surfaces, the most adverse of the sampled lead paths and splits,
    # and a fixed local air temperature. The shared surface factor is dimensionless.
    pairs=tuple(product(load.SPLIT,load.RLEAD))
    def largest(f):
        return max(max(solve(x,max(model.ESR.values()),s,l,f,rule)['case_C'])for s,l in pairs)
    low,high=.01,2.
    assert largest(low)>=LIMIT>largest(high)
    for _ in range(20):
        f=.5*(low+high)
        if largest(f)>=LIMIT:low=f
        else:high=f
    assert largest(low)>=LIMIT>largest(high)
    return [low,high]


def group(x):
    options=[]
    result={}
    for args in MODES:
        v=solve(x,*args)
        options.append((args,v))
    for rule in FORMS:
        bucket={}
        for a in load.AIR:
            entry=[(k,z)for k,z in options if k[3]==a and k[4]==rule]
            assert len(entry)==27
            (res,share,lead,_,_),peak=max(entry,key=lambda item:max(item[1]['case_C']))
            est=min(v['esr_limit']for k,v in entry)
            count=sum(max(v['case_C'])>=LIMIT for k,v in entry)
            assert (count>0)==(est<=max(model.ESR.values()))
            bucket[str(a)]=dict(case_C=peak['case_C'].tolist(),lead=lead,share=share,esr=res,over=int(count),
                max_C=float(max(peak['case_C'])),esr_limit=est,pad_W=peak['pad_W'].tolist(),
                air_W=peak['air_W'].tolist(),pad_C=peak['terminal_C'][:2].tolist(),
                ripple_W=peak['ripple_W'].tolist(),leak_W=peak['leak_W'].tolist())
        result[rule]=dict(air=bucket,fraction=area(x,rule))
    for j in range(0,len(options),2):
        assert min(options[j+1][1]['case_C']-options[j][1]['case_C'])>0.
    assert len(options)==162
    return dict(trials=len(options),maximum_K=max(v['check_K']for a,v in options),
         max_residual_W=max(v['residual_W']for a,v in options),temperature=result,
         highest_junction_C=float(max(max(v['terminal_C'][-4:])for a,v in options)),
         largest_change_K=float(max(max(abs(v['terminal_C'][-4:]-x['initial_C'][-4:]))for a,v in options)))
