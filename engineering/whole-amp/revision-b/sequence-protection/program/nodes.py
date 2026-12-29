"""Solve the actual 46-resistor node graph independently of the series reductions."""
from divider import np
from rails import T,CEILING,REFERENCE,ADJ,DRIFT

def circuit():
    u,a,g='OUT','ADJ','GND'
    parts={}
    for i,mid in enumerate(('M1','M2'),1):
        parts[f'U{i:02}A']=(u,mid,232)
        parts[f'U{i:02}B']=(mid,a,232)
    for i,ohms in enumerate([12000]*12+[2490,180],1):
        start='ADJ'if i==1 else f'N{i-1}'
        end='GND'if i==14 else f'N{i}'
        for k in 'ABC':parts[f'L{i:02}{k}']=(start,end,ohms)
    assert len(parts)==46
    return parts

def nodal(parts,failed,mode,vin,adjust,drift):
    renamed={}
    if mode=='short':
        a,b,_=parts[failed]
        if b in ('OUT','GND','ADJ'):a,b=b,a
        renamed[b]=a
    edges=[]
    for key,(left,right,r)in parts.items():
        if key==failed:continue
        a,b=renamed.get(left,left),renamed.get(right,right)
        d=drift[0 if key.startswith('U')else 1]
        edges.append((key,a,b,r*(1+d)))
    nodes=sorted({s for k,a,b,r in edges for s in (a,b)}-{'OUT','GND'})
    assert 'ADJ'in nodes
    fixed={'OUT':vin,'GND':0.}
    y=np.zeros((len(nodes),len(nodes)))
    rhs=np.zeros(len(nodes))
    rhs[nodes.index('ADJ')]=adjust
    for k,a,b,r in edges:
        for n,other in ((a,b),(b,a)):
            if n in fixed:continue
            i=nodes.index(n)
            y[i,i]+=1/r
            if other in fixed:rhs[i]+=fixed[other]/r
            else:y[i,nodes.index(other)]-=1/r
    v=np.linalg.solve(y,rhs)
    volt=dict(fixed,**dict(zip(nodes,v)))
    power={k:(volt[a]-volt[b])**2/r for k,a,b,r in edges}
    inlet=sum((volt[a]-volt[b])/r for k,a,b,r in edges if a=='OUT')
    err=float(max(abs(y@v-rhs)))
    work=abs(vin*inlet+adjust*volt['ADJ']-sum(power.values()))
    return vin-volt['ADJ'],inlet,power,err,work

def check(doc):
    parts=circuit()
    counts=0
    errors=[0.]*4
    seen=set()
    choices=[(None,doc['healthy'])]
    for q in doc['faults'].values():
        for k in q['names']:
            choices.append((k,q['result']))
            seen.add((k,q['result']['mode']))
    assert len(seen)==92 and {k for k,x in seen}==set(parts)
    max_body=0.
    for name,row in choices:
        limit=max(r['power_bound_W']for r in row['off'].values())
        for dt in ((0,0),(T,T),(T,-T),(-T,T),(-T,-T)):
            voltage,i,watts,err,checkpower=nodal(parts,name,row['mode'],CEILING,0.,dt)
            expect=CEILING/(row['upper_ohm']*(1+dt[0])+row['lower_ohm']*(1+dt[1]))
            assert max(watts.values())<=limit+1.e-10
            max_body=max(max_body,max(watts.values()))
            errors[0]=max(errors[0],err)
            errors[1]=max(errors[1],abs(float(checkpower)))
            errors[2]=max(errors[2],abs(float(i)-expect))
            counts+=1
        for label,index,sign,factor in (('low',0,1,1.),('nominal',1,0,1.),('high',2,-1,1+DRIFT)):
            vout=row['request']['request_V'][label]
            # Above 300 V this solves the requested mathematical ratio only.
            delta,i,watts,err,checkpower=nodal(parts,name,row['mode'],vout,
                          ADJ[index]*factor,(T*sign,-T*sign))
            errors[0]=max(errors[0],err)
            errors[1]=max(errors[1],abs(float(checkpower)))
            errors[3]=max(errors[3],abs(float(delta)-REFERENCE[index]*factor))
            if row['requested']:
                assert max(watts.values())<=max(r['power_bound_W']for r in row['requested'].values())+1.e-10
            counts+=1
    assert counts==744 and max(errors)<1.e-8
    return dict(cases=counts,healthy_or_faults=len(choices),passive_points=5,requested_points=3,
                worst_charge_chip_sample_W=float(max_body),kcl_error_A=errors[0],
                power_error_W=errors[1],off_current_error_A=errors[2],reference_error_V=errors[3])
