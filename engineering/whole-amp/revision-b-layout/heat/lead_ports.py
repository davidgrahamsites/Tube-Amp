"""Reduce four fixed-power resistors to eight body-to-pad changes. Verify with complete solves."""
from pathlib import Path
from unittest.mock import patch
import sys
import numpy as np
import lead_law as law
import review_heat as install
from review_heat import stack,DESIGNS,coupled,inputs,hashes,E,read,sha,dump

SIGNAL='325-drive-64'
DIRECT=[dict(effective_W_mK=k,diameter_mm=d,lift_mm=l,series_K_W=r)
        for k,d,l,r in [(15.,.50,4.,300.),(350.,.60,1.,0.)]]


def context(p,rows):
    opt=DESIGNS['leads']
    item=install.Sources(p,opt,rows,'close','scaled')
    pair=item.base
    indices=[pair.names.index(k)for k in law.NAMES]
    film=pair.names.index(law.AUX)
    leads=[(i,j)for i in indices for j in (0,1)]
    parts=[pair.reg.units[i]for i in indices]
    pads=[p.m.net.boards['main'].contacts(dict(pads=[x]))for x in rows[law.AUX]['pads']]
    def measure(t,heat):
        contact=pair.reg.local(t)
        b=pair.inv@(heat+(pair.g*contact).sum(axis=1))
        return np.array([*b[indices],*[contact[i,j]for i,j in leads],b[film],*[w@t[k]for k,w in pads]])
    geometry=[{k:float(q[k])for k in ('pitch_mm','L_mm','D_mm')}for q in parts]
    return item,indices,leads,measure,geometry


def solve(p,s,item,measure):
    power=np.array([s.lands[k]['W']for k in item.ref])
    heat=item.base.heats(power[:-5])
    with patch.object(coupled,'Axial',lambda *a:item):
        record,t=coupled.solve(p,s,DESIGNS['leads'])
    data=measure(t,heat)+p.air
    assert abs(record['conservation_error_W'])<1.e-6
    assert max(abs(data[j]-record['devices'][k]['body_C'])for j,k in enumerate(law.NAMES))<1.e-8
    return data,record


def perturb(p,s,item,leads,measure):
    # For a change in lead conductance, add power at the pad and subtract that power
    # at the body. Use the original solved system to propagate each signed pair.
    pair=item.base
    copper=p.t.matrix@p.inputs(s)[-1]
    def equation(t):return p.m.operator@t+item.coupling(t)-copper*(coupled.SLOPE*t)
    a=coupled.LinearOperator((p.n,p.n),matvec=equation,dtype=float)
    columns=[]
    residuals=[]
    for i,j in leads:
        probe=np.zeros(len(pair.names))
        probe[i]=-1.
        contacts=pair.g*(pair.inv@probe)[:,None]
        contacts[i,j]+=1.
        load=pair.reg.loss(contacts)
        t,flag=coupled.cg(a,load,M=p.m.pre,rtol=2.e-10,atol=1.e-13,maxiter=750)
        err=max(abs(equation(t)-load))
        assert flag==0 and err<1.e-8,(flag,err)
        residuals.append(float(err))
        columns.append(measure(t,probe))
        print('lead_ports.py',p.tag,p.h,pair.names[i],j,err,flush=True)
    z=np.array(columns).T
    # A face-to-body drop must respond symmetrically to equal and opposite injections.
    d=z[4:12]-z[:4].repeat(2,axis=0)
    symmetry=float(np.max(abs(d-d.T)))
    eig=np.linalg.eigvalsh((d+d.T)*.5)
    assert symmetry<1.e-5 and min(eig)>0,(symmetry,min(eig))
    return z,dict(reciprocity_K_W=symmetry,smallest_mode_K_W=float(min(eig)),residuals_W=residuals)


def alternate(p,s,rows,test,row):
    item,idx,leads,measure,_=context(p,rows)
    pair=item.base
    g=law.wires(row,test)
    for (i,j),new in zip(leads,g,strict=True):
        pair.reg.g[i,j]=new
    pair.g=pair.reg.g[:,:3]
    pair.inv=np.linalg.inv(pair.lap+np.diag(pair.reg.g.sum(axis=1)))
    fresh,record=solve(p,s,item,measure)
    result=law.predict(row,test)
    approx=np.array([*result['body_C'],*result['pads_C'],result['film_anchor_C'],*result['film_leads_C']])
    error=float(np.max(abs(fresh-approx)))
    assert error<.0001,error
    return dict(parameters=test,solved_C=fresh.tolist(),difference_K=error,
                energy_error_W=record['conservation_error_W'],residual_W=record['max_residual_W'])


def source(folder,h,mode):
    s,f,src=inputs(folder,SIGNAL)
    assert f is None
    ref=E/f'review-wide-{mode}-{h:g}-{SIGNAL}-close.json'
    prev=read(ref)
    assert prev['inputs']==hashes(install.dependencies('wide',src))
    assert prev['bridge_input']==install.sha_bytes(s.bridge)
    deps=[Path(__file__),Path(law.__file__),ref,*install.dependencies('wide',src)]
    return s,prev,hashes(deps)


def calculate(folder,h,mode):
    s,old,signature=source(folder,h,mode)
    with stack.circuit(folder,h,mode,'wide')as (p,rows):
        item,idx,leads,measure,geometry=context(p,rows)
        nominal,base=solve(p,s,item,measure)
        assert all(abs(base['devices'][key]['body_C']-old['result']['devices'][key]['body_C'])<1.e-6 for key in law.NAMES)
        z,proof=perturb(p,s,item,leads,measure)
        g=[float(item.base.g[i,j])for i,j in leads]
        row=dict(geometry=geometry,initial_W_K=g,response_K_W=z.tolist(),base_C=nominal.tolist())
        original=dict(effective_W_mK=50.,diameter_mm=.55,lift_mm=1.,series_K_W=0.)
        assert max(abs(law.wires(row,original)-g))<1.e-11
        assert max(abs(np.array(law.predict(row,original)['body_C'])-nominal[:4]))<1.e-9
        controls=[alternate(p,s,rows,t,row)for t in DIRECT]
        assert source(folder,h,mode)[2]==signature
    return dict(basis=row,summary=law.sweep(row),proof=proof,direct=controls,
       power_W={k:base['devices'][k]['power_W']for k in law.NAMES},inputs=signature,conditions=base['condition'],
       order=law.NAMES,signal=SIGNAL,grid_mm=h,mode=mode,release=False,hardware_verified=False,
       method='Change only the eight individual lead paths of the four Drive parts. Keep the close face spacing, original heat sources, the other leads and the Power bridge fixed. Apply the same lead choice to all four parts. Compare both ends with direct 3-board solutions. This is a sensitivity study only.')


def run(folder,job,verify):
    mode,pitch=job.split(':')
    h=float(pitch)
    out=E/f'lead-ports-{mode}-{h:g}.json'
    if not verify:dump(out,calculate(folder,h,mode))
    data=read(out)
    assert data['inputs']==source(folder,h,mode)[2]
    assert law.sweep(data['basis'])==data['summary']
    assert not data['hardware_verified'] and not data['release']
    assert all(r['difference_K']<.0001 and abs(r['energy_error_W'])<1.e-6 for r in data['direct'])
    assert min(data['proof']['residuals_W'])>=0 and max(data['proof']['residuals_W'])<1.e-8
    print('lead_ports.py',job,[data['summary'][k]['max_body_C']for k in ('low','high')],
          [r['difference_K']for r in data['direct']],flush=True)


if __name__=='__main__':
    law.controls()
    for job in sys.argv[2:]:
        if job!='--check':run(Path(sys.argv[1]),job,'--check'in sys.argv)
