"""Solve the eight individual Drive lead paths after the board responses have been reduced."""
from math import pi
from itertools import product
import numpy as np

NAMES=['R21','R146','R22','R145']
AUX='C141'
TRIALS=[15.,50.,100.,200.,350.]
WIRES=[.5,.55,.60]
LIFT=[1.,2.,4.]
ENDS=[0.,100.,300.]


def settings():
    for k,d,l,r in product(TRIALS,WIRES,LIFT,ENDS):
        yield dict(effective_W_mK=k,diameter_mm=d,lift_mm=l,series_K_W=r)


def conductance(u,trial):
    # Per lead. Keep contact resistance and body-to-cap loss in the series allowance.
    length=(u['pitch_mm']-u['L_mm']+u['D_mm'])/2+trial['lift_mm']
    area=pi*(trial['diameter_mm']/2)**2
    r=length*1000./(area*trial['effective_W_mK'])+trial['series_K_W']
    assert length>0 and r>0
    return 1./r


def wires(row,test):
    return np.repeat([conductance(u,test)for u in row['geometry']],2)


def predict(row,test):
    g=wires(row,test)
    g0=np.array(row['initial_W_K'])
    z=np.asarray(row['response_K_W'])
    temperatures=np.array(row['base_C'])
    assert z.shape==(15,8)and temperatures.shape==(15,)
    # First 4 entries are body temperatures. Next 8 entries are lead pads.
    # Last 3 entries are the C141 body proxy and its two pads.
    def fall(y):return y[:4].repeat(2,axis=0)-y[4:12]
    original=fall(temperatures)
    delta=g-g0
    system=np.eye(8)-delta[:,None]*fall(z)
    flow=np.linalg.solve(system,delta*original)
    result=temperatures+z@flow
    assert max(abs(flow-delta*fall(result)))<1.e-12
    assert np.isfinite(result).all()
    return dict(lead_W_K=g[0::2].tolist(),body_C=result[:4].tolist(),pads_C=result[4:12].tolist(),
          lead_W=(g*fall(result)).tolist(),film_anchor_C=float(result[12]),
          film_leads_C=result[13:].tolist(),rebalancing_W=flow.tolist(),
          max_body_C=float(max(result[:4])))


def controls():
    # Two lead ends see a fixed zero reference. A 1 W body has 2 W/K per lead initially.
    trial=dict(effective_W_mK=50.,diameter_mm=.55,lift_mm=1.,series_K_W=0.)
    u=dict(pitch_mm=15.24,L_mm=9.,D_mm=3.9)
    g=conductance(u,trial)
    data=np.zeros((15,8))
    for k in range(4):data[k,2*k:2*k+2]=-.25
    row=dict(geometry=[u]*4,initial_W_K=[2.]*8,response_K_W=data.tolist(),base_C=[.25]*4+[0.]*11)
    test=predict(row,trial)
    assert max(abs(np.asarray(test['body_C'])-.5/g))<1.e-7
    assert max(abs(np.asarray(test['lead_W'])-.5))<1.e-11
    return dict(analytic_C=.5/g,numerical_C=test['body_C'][0])


def sweep(row):
    data=[dict(choice=t,**predict(row,t))for t in settings()]
    assert len(data)==135
    lower=min(data,key=lambda x:x['max_body_C'])
    upper=max(data,key=lambda x:x['max_body_C'])
    return dict(low=lower,high=upper,count=len(data),tests=data)
