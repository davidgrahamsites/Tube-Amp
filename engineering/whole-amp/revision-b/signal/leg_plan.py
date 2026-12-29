"""Rank three linked LC and timing trials against the prior low-level band. No release decision."""
from dataclasses import dataclass,asdict
from pathlib import Path
import json
import sys
import numpy as np
import leg_bands as b
from leg_bands import a,read,E,snap,rm,FREQ,sha

BAND=E/'leg-bands.json'
OUT=E/'choke-plan.json'
K=.00393
TOLERANCE=dict(timing=.0005,divider=.0006,track=.006,bridge=.10,resistor=.0006,stray_pF=0.,
               inductor=.002,capacitor=.001,fixed=7500.,pot=1000.)


@dataclass(frozen=True)
class Part:
    n:str
    uH:float
    r20_mohm:float

    def choke(self,side,warm):
        step=65 if warm and side==0 else 5
        return self.r20_mohm*.001*(1.1 if side==0 else .9)*(1+K*step)

    def leg(self,side,warm):
        return (.135 if warm and side==0 else .09)+self.choke(side,warm)

    def lc(self,side):
        sign=side*2-1
        return self.uH*(1+sign*TOLERANCE['inductor']),680*(1+sign*TOLERANCE['capacitor'])


PARTS={v.n:v for v in [Part('744325650',6.5,12.5),Part('744325780',7.8,13.6),Part('7443251000',10.,16.3)]}


def ratios(x):
    return x/x[...,9:10]


def endpoints(v,cf,cg):
    q=v['request']
    edge=v['calibration']['corner']
    sign=2*q['edge']-1
    x,y=edge['before'][:],edge['after'][:]
    for j,value in [(5,cf),(6,cg)]:
        x[j]=value*1.e-12*(1-sign*TOLERANCE['timing'])
        y[j]=value*1.e-12*(1-sign*(TOLERANCE['timing']+.0018))
    return x,y


class Estimate:
    def __init__(self,case,linear,band,part,control):
        self.row=case
        side=case['request']['edge']
        assert case['key']==band['key']==linear['key']
        self.sign=2*side-1
        self.limit=case['result']['limits_V'][side]
        z=case['calibration']['corner']
        self.initial=z['before']
        self.proxy=z['proxy']
        cold=np.array(band['real_S'])+1j*np.array(band['imag_S'])
        hot=complex(*linear['final']['Y_S'])
        orig=b.parts(case)
        new=part.lc(side)
        at_fit=b.ratio(FREQ,cold,orig,part.leg(side,False),*new)
        under_load=b.ratio(20000,hot,orig,part.leg(side,True),*new)
        self.level=case['result']['peak_V']*under_load/at_fit[9]/self.proxy
        a0=rm.proxy(FREQ,self.initial)
        self.before=ratios(at_fit*np.array(band['gain'])/a0)/ratios(control)
        self.baseline_dB=float(max(abs(20*np.log10(ratios(np.array(band['gain']))/ratios(control)))))

    def headroom(self,cf,cg):
        x,y=endpoints(self.row,cf,cg)
        estimate=self.level*rm.proxy(20000,y)/rm.proxy(1000,x)
        return self.sign*(self.limit-estimate)

    def changes(self,cf,cg):
        x,_=endpoints(self.row,cf[:,None],cg[:,None])
        return np.max(abs(20*np.log10(self.before*ratios(rm.proxy(FREQ,x)))),axis=1)


def pick(pair):
    # Find the nearest equal-margin feedback setting per ground-capacitor setting.
    x,y=pair
    cg=np.arange(540,1021,dtype=float)
    cf=np.arange(850,2251,dtype=float)
    lo=x.headroom(cf[:,None],cg)
    hi=y.headroom(cf[:,None],cg)
    margin=np.minimum(lo,hi)
    best=margin.argmax(axis=0)
    edge=margin[best,np.arange(len(cg))]
    cf=cf[best]
    shape=np.maximum(x.changes(cf,cg),y.changes(cf,cg))
    assert np.isfinite(edge).all() and np.isfinite(shape).all()
    # Retain reasonable band shape. This is a ranking penalty, not a frequency-response limit.
    choice=int(np.argmax(edge-.35*shape))
    def offer(k):
        return dict(Cf_pF=int(cf[k]),Cg_pF=int(cg[k]),worst_V=float(edge[k]),change_dB=float(shape[k]),
               margins_V=[float(z.headroom(cf[k],cg[k])) for z in pair])
    return dict(selected=offer(choice),best_margin=offer(int(edge.argmax())),nearest_band=offer(int(shape.argmin())),
          old_change_dB=max(x.baseline_dB,y.baseline_dB),tested_pairs=1401*len(cg))


def trials(folder,parts=tuple(PARTS)):
    bank=read(BAND)
    assert bank['inputs'][b.TABLE.name]==sha(b.TABLE)
    assert bank['frequency_Hz']==FREQ.tolist()
    data=list(snap.jobs(folder,['screen']))
    ac=read(b.TABLE)['rows']
    target=np.array(bank['reference']['gain'])
    for name in parts:
        part=PARTS[name]
        for j in range(0,len(data),2):
            pair=[Estimate(data[i],ac[i],bank['rows'][i],part,target)for i in (j,j+1)]
            q=data[j]['request']
            v=data[j+1]['request']
            assert v['low']==q['low'] and v['pf']==q['pf'] and q['edge']==0 and v['edge']==1
            result=pick(pair)
            yield dict(part=name,pF=q['pf'],low_ohm=q['low'],**result)


def run(folder,check):
    rows=[]
    for row in trials(folder):
        rows.append(row)
        v=row['selected']
        print('leg_plan.py',row['part'],row['pF'],row['low_ohm'],v['Cf_pF'],v['Cg_pF'],
              round(v['worst_V'],4),round(v['change_dB'],4),round(row['old_change_dB'],4),flush=True)
    paths=[Path(p)for p in (__file__,b.__file__,a.__file__,snap.__file__,rm.__file__,b.TABLE,BAND)]
    inputs={p.name:sha(p)for p in paths}
    record=dict(inputs=inputs,allowance=TOLERANCE,rows=rows,candidates={k:asdict(v)for k,v in PARTS.items()},
      method='Estimate before selecting full transient tests. Use calibrated AC and existing high-level anchors. For each of 481 Cg targets retain the best paired margin over 1401 Cf targets. Rank that margin minus 0.35 V per dB departure from the historical normalized 100 Hz to 20 kHz band. Use 90 mOhm cold and 135 mOhm hot as trial switch values. Effective L and output C must be selected. This is not a tolerance guarantee or a supplier order.',
      hardware_verified=False,release=False)
    if check:assert record==read(OUT)
    else:OUT.write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),'--check'in sys.argv)
