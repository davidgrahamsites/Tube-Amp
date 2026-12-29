"""Solve incremental heat flow on the coupled three-board network. Keep the electrical drive fixed."""
from pathlib import Path
from unittest.mock import patch
import sys,gc,json,hashlib
import numpy as np
from sources_open import fit,heat,capture,read,sha,OUTPUT,HERE,E,HOLD,TAG
from review_heat import coupled
PULSE=.25
SHAPES=(('target',1.),('shielded',1.),('target',.5),('shielded',.5))


def names(p,rows,wanted):
    labels=list(p.ids)
    matrix=p.p.tolil()
    assert len(labels)==430 and set(rows)=={'C141','R21','R22','R145','R146'}
    matrix.resize((432,p.n))
    for k,part in rows.items():
        if k not in labels:labels.append(k)
        j=labels.index(k)
        pos,weight=p.m.net.boards['main'].contacts(part)
        matrix.rows[j]=list(map(int,pos))
        matrix.data[j]=list(map(float,weight))
    assert len(set(labels))==432
    readout=matrix.tocsr()
    assert np.max(abs(readout.sum(axis=1).A1-1))<1.e-9
    take=[labels.index(k) for k in wanted]
    assert (readout[take]-p.deposit[take]).nnz==0
    return labels,readout,take


def stamp(work,mode,pitch):
    source=read(OUTPUT)
    raw,s,dependencies,origin=capture(work,mode,pitch,TAG)
    main=work/'discharge'/f'review-wide-{mode}-{pitch:g}-{TAG}-nominal.json'
    assert read(main)['boards']==source['boards'] and set(raw['land_C'])>=set(source['ports'])
    assert {k for k,v in s.lands.items()if v['type']=='open'}==set(source['nominal_example_W'])
    tested={p.name:sha(p)for p in (Path(__file__),HERE/'sources_open.py',OUTPUT,main)}
    return source,s,raw,dict(mode=mode,pitch_mm=pitch,board=source['boards'],source=tested,
        prior=dependencies,model=TAG,signal=heat.full(s),watts=PULSE,**HOLD)


class Model:
    def __init__(self,p,rows,s,base,sources):
        self.p,self.rows,self.s,self.base=p,rows,s,base
        self.design=heat.DESIGNS['leads']
        self.devices=heat.Sources(p,self.design,rows,'nominal','scaled')
        self.refs=sorted(sources['ports'])
        self.labels,self.readout,self.take=names(p,rows,self.refs)
        assert set(self.labels)==set(base['land_C'])
        assert set(self.refs).isdisjoint(self.devices.ref)
        assert all(p.names[i]==(sources['ports'][ref]['board'],ref)for ref,i in zip(self.refs,self.take,strict=True))
        self.feed=self.readout[self.take]
        self.copper=p.t.matrix@p.t.apply(s)[0]
        assert abs(self.copper.sum()-base['watts']['copper_80'])<1.e-8 and self.copper.min()>-1.e-10
        self.mat=coupled.LinearOperator((p.n,p.n),matvec=self.apply,dtype=float)
        self.names=self.labels+list(p.m.chips)
        self.initial=np.r_[[base['land_C'][k]['mean_C']for k in self.labels],
                 [base['balance']['junction_C'][k]for k in p.m.chips]]

    def apply(self,x):
        return self.p.m.operator@x+self.devices.coupling(x)-self.copper*(coupled.SLOPE*x)

    def trace(self,index):
        # Read solder pairs and the four sink-coupled devices independently.
        watts=self.feed[[index]].toarray().ravel()*PULSE
        assert abs(watts.sum()-PULSE)<1.e-10
        steps=[]
        x,code=coupled.cg(self.mat,watts,M=self.p.m.pre,rtol=2.e-10,atol=1.e-13,maxiter=750,callback=lambda a:steps.append(1))
        err=float(np.max(abs(self.apply(x)-watts)))
        assert code==0 and err<1.e-8 and x.min()>-1.e-5,(code,err,x.min())
        faces,_=self.p.m.net.budget(x)
        _,_,released=self.devices.report(x,np.zeros(len(self.devices.ref)),0.)
        extra=coupled.SLOPE*float(self.copper@x)
        difference=float(PULSE+extra-sum(faces.values())-released)
        assert abs(difference)<1.e-6
        check=dict(ref=self.refs[index],external_W=faces,body_air_W=float(released),copper_W=extra,
            balance_W=difference,residual_W=err,steps=len(steps),peak_K_W=float(x.max()/PULSE))
        response=np.r_[self.readout@x,[x[i]for i in self.p.m.chips.values()]]/PULSE
        return response,check

    def direct(self,generated,weights):
        # Recompute the whole network. Use simultaneous inputs only for this numerical control.
        assert abs(weights.sum()-PULSE)<1.e-10
        add=self.feed.T@weights
        with patch.object(coupled,'Axial',lambda *args:self.devices):
            record,field=coupled.solve(self.p,self.s,self.design,extra=add)
        heat.split_load.replace_land_values(record,self.p,field,self.rows)
        measured=np.r_[[record['land_C'][k]['mean_C']for k in self.labels],
                   [record['balance']['junction_C'][k]for k in self.p.m.chips]]
        error=float(np.max(abs(measured-self.initial-weights@generated)))
        assert error<1.e-5,error
        return dict(control_W=weights.tolist(),max_error_K=error,balance_W=record['conservation_error_W'],
            residual_W=record['max_residual_W'])


def solve(work,mode,pitch,source,s,base,code):
    key=f'{mode}-{pitch:g}'
    waves=work/'additional-ports'
    waves.mkdir(exist_ok=True)
    with fit.circuit(work,pitch,mode)as(p,rows):
        model=Model(p,rows,s,base,source)
        result=[]
        status=[]
        for i,ref in enumerate(model.refs):
            path=waves/f'{key}-{ref}.npz'
            if not path.exists():
                column,check=model.trace(i)
                temp=path.with_suffix('.temp.npz')
                np.savez_compressed(temp,response=column,stamp=code,detail=encode(check))
                temp.replace(path)
            with np.load(path,allow_pickle=False)as record:
                assert str(record['stamp'])==code,path
                result.append(record['response'])
                check=json.loads(str(record['detail']))
            assert check['ref']==ref
            status.append(check)
            print('response_open.py',key,i+1,'of',len(model.refs),ref,round(result[-1][model.take[i]],6),flush=True)
        array=np.array(result)
        # One uniformly distributed source and one independent skewed group test both sides.
        trials=[np.ones(56),((np.arange(56)*13+3)%19)**2]
        checks=[model.direct(array,a*(PULSE/a.sum()))for a in trials]
        return array,dict(outputs=model.names,ports=model.refs,initial_C=model.initial.tolist(),air_C=p.air,
            system_nodes=p.n,columns=status,controls=checks,common=code)


def verify(array,doc,code):
    assert doc['common']==code
    assert array.shape==(56,436) and np.isfinite(array).all() and array.min()>-1.e-5
    ids=[doc['outputs'][:432].index(k)for k in doc['ports']]
    m=array[:,ids]
    symmetry=float(np.max(abs(m-m.T)))
    assert symmetry<1.e-5 and min(np.linalg.eigvalsh((m+m.T)*.5))>0.
    assert len(doc['controls'])==2 and len(doc['columns'])==56
    for i,v in enumerate(doc['columns']):
        assert v['ref']==doc['ports'][i] and abs(v['balance_W'])<1.e-6 and v['residual_W']<1.e-8
        balance=PULSE+v['copper_W']-sum(v['external_W'].values())-v['body_air_W']
        assert abs(balance-v['balance_W'])<1.e-10 and max(array[i])<=v['peak_K_W']+1.e-6
    for v in doc['controls']:
        assert v['max_error_K']<1.e-5 and abs(v['balance_W'])<1.e-6 and v['residual_W']<1.e-8
        assert abs(sum(v['control_W'])-PULSE)<1.e-10
    return symmetry


def encode(x):
    return json.dumps(x,sort_keys=True,allow_nan=False,separators=(',',':'))


def run(work,spec,check):
    assert L_ROOT not in work.resolve().parents
    mode,step=spec.split(':')
    pitch=float(step)
    assert (mode,pitch) in SHAPES
    source,s,base,signature=stamp(work,mode,pitch)
    code=hashlib.sha256(encode(signature).encode()).hexdigest()
    target=E/f'response-{mode}-{pitch:g}.json'
    matrix=target.with_suffix('.npz')
    if not check:
        array,payload=solve(work,mode,pitch,source,s,base,code)
        error=verify(array,payload,code)
        np.savez_compressed(matrix,K_W=array)
        data=dict(**signature,details=payload,matrix_hash=sha(matrix),max_reciprocity_K_W=error)
        target.write_text(encode(data)+'\n')
    doc=read(target)
    assert all(doc[k]==v for k,v in json.loads(encode(signature)).items())
    assert doc['matrix_hash']==sha(matrix)
    with np.load(matrix,allow_pickle=False)as f:
        assert verify(f['K_W'],doc['details'],code)==doc['max_reciprocity_K_W']
    print('response_open.py verified',spec,doc['max_reciprocity_K_W'],flush=True)


L_ROOT=HERE.parents[3]
if __name__=='__main__':
    assert __debug__
    for arg in sys.argv[2:]:
        if arg!='--check':
            run(Path(sys.argv[1]),arg,'--check' in sys.argv)
            gc.collect()
