"""FB-501. Compare discharge networks without changing the FB-496 baseline."""
from pathlib import Path
from unittest.mock import patch
import sys
D=Path(__file__).resolve().parent
E=D/'evidence'
sys.path[:0]=[str(D.parent),str(D.parent/'reserve')]
import return_path as prior
from paired import a,params
import importlib.util
spec=importlib.util.spec_from_file_location('guard_reserve',D.parent/'reserve/reserve.py')
reserve=importlib.util.module_from_spec(spec)
spec.loader.exec_module(reserve)
sp=a.sp
sys.path.insert(0,str(D))

def add(net,load,p):
    # All feeds downstream of the two series diodes stay in the existing current check.
    offset=p.get('offset',0.)
    r=p.get('r',220000.)
    low=p.get('low',False)
    tol=.99 if low else 1.01
    lines=[f'Vret ret 0 {-offset}']
    for l in ['A','B']:
        if p.get('open')==l or p.get('open')=='both':continue
        n=3 if p.get('short')==l else 4
        nodes=['aftercut']+[f'node{l}{i}'for i in range(1,n)]+['ret']
        for j in range(n):
            lines.append(f'Rsh{l}{j} {nodes[j]} {nodes[j+1]} {r*tol}')
    # Each diode has its own reverse current allowance. Do not assume voltage sharing.
    lines += [f".model Dstop D(IS={p.get('is_n',2)}n N=1.5 RS=.3 CJO={p.get('cj',30)}p TT={p.get('tt',75)}n)"]
    for i,(an,cat) in enumerate((('aftercut','dmid'),('dmid',load))):
        if p.get('jam',0)>i:
            lines.append(f'Rclosed{i} {an} {cat} .01')
        else:
            lines += [f'Dblock{i} {an} {cat} Dstop',f"Brev{i} {cat} {an} I={p.get('rev',50)}u*max(0,tanh(V({cat},{an})/5))"]
    if p.get('clamp',False):
        lines.extend(['Dcatch 0 aftercut Dstop',f"Bcatch aftercut 0 I={p.get('catch_uA',0)}u*max(0,tanh(V(aftercut)/5))"])
    if p.get('dirt'):lines.append(f"Iboard {p.get('source','supply')} aftercut {p['dirt']}u")
    return a.swap(net,'.end','\n'.join(lines)+'\n.end')

def build(p):
    if 'replay' in p:
        # Replay the archived primary case. Add the independent path upstream.
        cfg=dict(p['replay'],return_path='none')
        with patch.object(a,'primary',prior.model):
            net=a.build(cfg)
        net=a.swap(net,'Vbus supply 0 550','Vbus upstream 0 550')
        extra=reserve.branch(dict(oc=p.get('oc',True),permit=p['delay'],leak=p.get('stage',50)))
        net=a.swap(net,'.end',extra+'\n.end')
        if 'main' in p:net=net.replace('I=.0001*tanh',f"I={p['main']}u*tanh")
    elif p.get('third'):
        net=reserve.build(dict(v=p['v'],return_path='none',leak=p.get('leak',50),permit=p['delay'],
                        oc=p.get('oc',False),bus=p.get('bus',550),ov=p.get('ov',True),weld=p.get('weld',True),direct=p.get('direct',False),lost=p.get('lost',False)))
    else:
        c=params(return_path='none',event='guard',initial=p['v'],monitor=p['delay'],fail=p.get('fail','A'),
                law=p.get('law',1),oc=False,aux_weld=p.get('weld',True),supply=p.get('weld',True),
                main_oc=p.get('oc',False),direct=p.get('direct',False))
        with patch.object(a,'primary',prior.model):
            net=a.build(c)
        assert 'I=.0001*tanh' in net
        net=net.replace('I=.0001*tanh',f"I={p.get('leak',100)}u*tanh")
    if p.get('solver')=='direct':
        net=a.swap(net,'.end','.options gminsteps=0 srcsteps=0\n.end')
    if p.get('solver')=='hot':
        net=a.swap(net,'.end','.nodeset V(hold)=1 V(lat)=1 V(r4hold)=1 V(control)=11 V(supply)=550 V(aftercut)=550 V(screen)=550\n.end')
    if p.get('solver')=='preset':
        net=a.swap(net,'.end','.ic V(hold)=1 V(lat)=1 V(r4hold)=1 V(control)=10.986 V(supply)=550 V(aftercut)=550 V(screen)=550\n.end')
    if 'gate' in p:
        from gate import replace_gate
        net=replace_gate(net,p['gate'])
    if 'veto' in p:
        net=a.swap(net,'V4limit3 r4oc_ref 0 2.18',f"V4limit3 r4oc_ref 0 {p['veto']}")
    if p.get('collapse'):
        old='Vbus '+('upstream' if p.get('third') else 'supply')+' 0 '
        net=a.swap(net,old+'550',old+'PWL(0 550 110u 550 140u 0)')
        net=a.swap(net,'.end','Dbody aftercut screen Dbd\n.model Dbd D(IS=5n N=1.5 RS=.1)\n.end')
    if p.get('old'):return prior.adapt(net,'open')
    net=a.swap(net,'Sfault aftercut load short 0 THROUGH','Sfault protectedfeed load short 0 THROUGH')
    return add(net,'protectedfeed',p)
