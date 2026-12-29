"""Return filter with the saved 21 paths. Hold an initial gain adjustment through drift."""
from itertools import product
import numpy as np

NAMES=('ACIN','DIV','SUM_LP','LP_IN')
BOARDS=('lighter','bare','center','masked','heavier')


def matrix(branches):
    c=np.zeros((4,4))
    assert len(branches)==21
    for a,b,q in branches:
        for first,other in ((a,b),(b,a)):
            if first not in NAMES:continue
            i=NAMES.index(first)
            c[i,i]+=q
            if other=='EQ_OUT':c[i,3]-=q
            elif other in NAMES:c[i,NAMES.index(other)]-=q
            else:assert other in ('GND','BIAS5','BENCH_15V','EQMID')
    return c


def solve(hz,parts,link,delta,front,added,extra):
    # Four complex unknowns at a time. EQ_OUT follows LP_IN. Both reference nodes are AC ground.
    # Extra is ACIN to ground, DIV to ground, SUM_LP to ground, LP_IN to ground and SUM_LP to EQ_OUT.
    r3,r4,r5,r6,ci,cf,cg=parts[:7]
    s=2j*np.pi*hz
    a,b,c,d=1/(r3+front),1/r4,1/r5,1/r6
    gf=1/4.7e6 if added else 0.
    y0=np.array([[s*ci+gf+a,-a,0.,0.],[-a,a+b+c,-c,0.],[0.,-c,c+d+s*cf,-d-s*cf],[0.,0.,-d,d+s*cg]])
    y=y0+s*1e-12*np.asarray(link)
    y=np.broadcast_to(y,(len(delta),4,4)).copy()
    for j in range(4):y[:,j,j]+=s*1e-12*extra[:,j]
    y[:,2,2]+=s*1e-12*extra[:,4]
    y[:,2,3]-=s*1e-12*extra[:,4]
    y[:,3,3]+=s*1e-12*delta
    source=np.zeros((len(delta),4,1),complex)
    source[:,0,0]=s*ci
    return np.linalg.solve(y,source)[:,3,0]


def grid(branches,fit,base_board,pad,shifts):
    # Repeat the five copper and dielectric estimates. Spread four additional loading terms independently.
    side=np.array(list(product((0.,15.),*(-np.ones(4)[:,None]*np.array([pad,-pad])))))
    options=list(product(BOARDS,range(len(side))))
    extra=np.array([side[n] for b,n in options])
    boards=np.array([matrix(branches[b])for b,n in options])
    ref=matrix(branches[base_board])
    n=len(extra)
    data={}
    for f,stage in ((1000,'before'),(20000,'after')):
        parts=fit['corner'][stage]
        direct=solve(f,parts,ref,np.zeros(1),0.,False,np.zeros((1,5)))[0]
        batch=solve(f,parts,np.tile(boards,(len(shifts),1,1)),np.repeat(shifts,n),.7,True,
                    np.tile(extra,(len(shifts),1)))
        data[stage]=np.abs(batch.reshape(len(shifts),n)/direct)
    # Retain the paired row for temperature. Do not combine two time periods from different boards.
    return data,options,extra


def gain_ratio(fit,index,cal,shunt,setting_error,drift=True):
    # The saved R909 and feedback drift are built into each original hot leg.
    s=(1.,-1.)[index]
    r0=fit['initial_leg_ohm']
    hot=fit['final_leg_ohm']
    rf=fit['rf_ohm']
    assert abs(9100*(1+s*.0006)+fit['trim_ohm']*(1+s*.006)-hot)<1e-8
    target=46000./((1+46000./r0)/cal-1.)-9100
    if shunt:
        # Setting error is on the physical wiper. The initial shunt is selected at calibration.
        wiper=target*shunt/(shunt-target)
        r=shunt*(1+s*.0015*drift)
        w=wiper*(1+s*.006*drift)+s*setting_error
        eff=w*r/(w+r)
    else:
        wiper=target
        eff=wiper*(1+s*.006*drift)+s*setting_error
    leg=9100*(1+s*.0006)+eff
    return (1+rf/leg)/(1+rf/hot),target,wiper
