"""Solve the two reservoir heat injections on the same review-board network as each load."""
from pathlib import Path
from unittest.mock import patch
import gc
from contextlib import ExitStack
import sys
import numpy as np
import review_cases as plan
import review_heat as h
from review_heat import E,read,sha,dump,stack,coupled
from reservoir import CANS

PULSE=.25
CONTROL={'0-quiet-64','102-drive-64','453-drive-64','325'}
WATCH=(*CANS,'J1109','D3','D4','D5','D6','R503')
FIRST=(*sorted(CONTROL),*(x for x in plan.TAGS if x not in CONTROL))


def capture(root,mode,step,tag):
    f=E/f'review-wide-{mode}-{step:g}-{tag}-nominal.json'
    doc=read(f)
    s,event,origin=h.inputs(root,tag)
    assert event is None and not doc['release']and not doc['hardware_verified']
    assert doc['circuit']==h.full(s)and doc['bridge_input']==h.sha_bytes(s.bridge)
    assert doc['inputs']==h.hashes(h.dependencies('wide',origin))
    assert (doc['mode'],doc['step_mm'],doc['signal'],doc['state'])==(mode,step,tag,'nominal')
    assert len(origin)==1
    files=[f,*origin,Path(__file__),Path(plan.__file__),plan.PROOF]
    return doc['result'],s,h.hashes(files),origin[0]


class Response:
    def __init__(self,p,points):
        self.p=p
        self.kind=h.DESIGNS['leads']
        self.device=h.Sources(p,self.kind,points,'nominal','scaled')
        ids=[p.ids.index(k) for k in WATCH]
        self.read=p.p[ids]
        self.feed=self.read[:2]
        assert (self.feed-p.deposit[ids[:2]]).nnz==0
        assert set(CANS).isdisjoint(self.device.ref)
        self.starts=[None,None]

    def apply(self,s,initial,control):
        p=self.p
        model=p.m
        item=self.device
        coeff=p.t.apply(s)[0]
        copper=p.t.matrix@coeff
        assert copper.min()>-1.e-10 and abs(copper.sum()-initial['watts']['copper_80'])<1.e-9
        def operator(field):
            return model.operator@field+item.coupling(field)-copper*(coupled.SLOPE*field)
        mat=coupled.LinearOperator((p.n,p.n),matvec=operator,dtype=float)
        changes=[]
        checks=[]
        for i in range(2):
            addition=self.feed[[i]].toarray().ravel()*PULSE
            assert abs(addition.sum()-PULSE)<1.e-10
            steps=[]
            x,flag=coupled.cg(mat,addition,x0=self.starts[i],M=model.pre,rtol=2.e-10,
                             atol=1.e-13,maxiter=750,callback=lambda y:steps.append(1))
            err=np.max(abs(operator(x)-addition))
            assert flag==0 and err<1.e-8 and x.min()>-1.e-5
            self.starts[i]=x
            env,_=model.net.budget(x)
            _,_,released=item.report(x,np.zeros(len(item.ref)),0.)
            diff=PULSE+coupled.SLOPE*float(copper@x)-sum(env.values())-released
            assert abs(diff)<1.e-6
            changes.append(np.r_[self.read@x,[x[j]for j in model.chips.values()]]/PULSE)
            checks.append(dict(residual_W=float(err),balance_W=float(diff),iterations=len(steps)))
        a=np.array(changes).T
        theta=a[:2]
        assert np.max(abs(theta-theta.T))<1.e-5 and np.min(np.linalg.eigvalsh(theta))>0.
        values=np.r_[[initial['land_C'][k]['mean_C']for k in WATCH],
                     [initial['balance']['junction_C'][k]for k in model.chips]]
        proof=None
        if control:
            # Test both ports together, with a different injection from either basis vector.
            watts=np.array([.055,.115])
            addon=self.feed.T@watts
            with patch.object(coupled,'Axial',lambda *args:item):
                updated,_=coupled.solve(p,s,self.kind,extra=addon)
            measured=np.r_[[updated['land_C'][k]['mean_C']for k in WATCH],
                           [updated['balance']['junction_C'][k]for k in model.chips]]
            change=float(np.max(abs(measured-values-a@watts)))
            assert change<1.e-5
            proof=dict(extra_W=watts.tolist(),difference_K=change,balance_W=updated['conservation_error_W'])
        return dict(land_matrix_K_W=theta.tolist(),response_K_W=a.tolist(),start_C=values.tolist(),
            refs=[*WATCH,*model.chips],injection_W=PULSE,air_C=p.air,share=model.options.to_board,
            checks=checks,direct=proof)


def run(root,spec,verify=False):
    mode,pitch,*which=spec.split(':')
    step=float(pitch)
    tags=which[0].split(',')if which else FIRST
    assert mode in ('target','shielded')and step in (1.,.5) and set(tags)<=set(FIRST)
    system=None
    with ExitStack()as contexts:
        for tag in tags:
            base,s,inputs,wave=capture(root,mode,step,tag)
            out=E/f'review-cans-{mode}-{step:g}-{tag}.json'
            if not verify and not out.exists():
                if system is None:
                    system=Response(*contexts.enter_context(stack.circuit(root,step,mode,'wide')))
                answer=system.apply(s,base,tag in CONTROL)
                dump(out,dict(response=answer,mode=mode,step_mm=step,signal=tag,source=wave.name,inputs=inputs,
                              circuit=h.full(s),devices={k:s.lands[k]for k in CANS},release=False,hardware_verified=False))
            result=read(out)
            assert not result['hardware_verified']and not result['release']
            assert result['inputs']==inputs and result['circuit']==h.full(s)
            assert (result['source'],result['mode'],result['step_mm'],result['signal'])==(wave.name,mode,step,tag)
            assert result['devices']=={k:s.lands[k]for k in CANS}
            v=result['response']
            assert v['start_C'][:2]==[base['land_C'][k]['mean_C']for k in CANS]
            assert v['land_matrix_K_W']==v['response_K_W'][:2]and v['injection_W']==PULSE
            assert all(r['residual_W']<1.e-8 and abs(r['balance_W'])<1.e-6 for r in v['checks'])
            assert bool(v['direct'])==(tag in CONTROL)
            if tag in CONTROL:assert v['direct']['difference_K']<1.e-5
            print('review_can_ports.py',mode,step,tag,[round(v['land_matrix_K_W'][i][i],6)for i in range(2)],
                  [q['iterations']for q in v['checks']],v['direct'],flush=True)


if __name__=='__main__':
    for token in sys.argv[2:]:
        if token!='--check':
            run(Path(sys.argv[1]),token,'--check'in sys.argv)
            gc.collect()
