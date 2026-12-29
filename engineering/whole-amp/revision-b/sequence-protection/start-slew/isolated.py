"""Run one case at a time. Keep incomplete computations separate from rejected designs."""
import json
from deck import HERE
E=HERE/'evidence'
R=E/'isolated.json'
FAST=dict(drive=11,threshold=3,law=1,on=4.2,rc=14250,cap=26.4e-9,deg=11.4,leak_uA=10,feed=149700,stray=2,sink=71.4)
SLOW=dict(drive=9.4,threshold=5,on=12.5,rc=15750,cap=39.6e-9,deg=12.6,leak_uA=-10,swap=True,resistance=714,sink=71.4)

def jobs():
    yield 'initial',dict(kind='original'),.05
    yield 'no_backup',dict(kind='plain',knee=0),.05
    yield 'shunt',dict(kind='shunt',knee=0),.05
    yield 'shunt_both',dict(kind='shunt'),.05
    yield 'without_sense',dict(kind='gate',**FAST) | {'deg':0},1.
    yield 'lost_both_returns',dict(kind='gate',fault='bothOpen',law='fet'),1.
    for i,corner in enumerate(({},FAST,SLOW)):
        for absent in (False,True):
            for fault in ('none','Rshort','Copen','senseShort','Dshort','sinkOpen'):
                p=dict(kind='gate',**corner)
                p.update(law='fet',fault=fault,absent=absent)
                yield 'main',p,1.
    for exponent in (1,3):
        for fault in ('none','Rshort','Copen','senseShort','Dshort','sinkOpen'):
            p=dict(kind='gate',**FAST)
            p.update(fault=fault,absent=True,law=exponent)
            yield 'sensitivity',p,1.
    for base in (FAST,SLOW):
        p=dict(kind='gate',**base)
        p.update(fault='sinkOpen',absent=True,law=1,cap=39.6e-9,sink=71.4)
        yield 'opening',p,1.
    for p in [dict(kind='gate',**FAST)|{'fault':'senseShort'},dict(kind='gate',**FAST)|{'law':'fet','absent':False},
              dict(kind='gate',**SLOW)|{'law':'fet','absent':False},dict(kind='gate',**FAST)|{'fault':'sinkOpen','cap':39.6e-9}]:
        yield 'refine',p,.25
    for p in (FAST,SLOW,{}):
        yield 'diagnostic',dict(kind='gate',**p,absent=False),1.

def simulate():
    from solve import solve
    rows=[]
    for i,(tag,p,dt) in enumerate(jobs()):
        try:
            row=solve(p,dt*1e-6)
            print(i,tag,round(row['switch_A'],5),round(row['input_A'],5),round(row.get('opening_us') or 0,2),flush=True)
        except AssertionError as err:
            if 'timestep too small' not in str(err).lower():raise
            row=dict(case=p,max_step_s=dt*1e-6,incomplete='Solver timestep failed. No peak accepted.')
            print(i,tag,'unresolved',flush=True)
        rows.append(dict(group=tag,**row))
    R.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
if __name__=='__main__':simulate()
