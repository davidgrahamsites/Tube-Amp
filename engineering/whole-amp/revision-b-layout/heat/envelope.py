"""Resolve every auxiliary replay using linear superposition. Verify at a withheld electrical case."""
import gc
from pathlib import Path
import sys
import json
from dataclasses import asdict
import numpy as np
from scipy.linalg import qr,solve_triangular
from evaluate import Problem
from scenarios import HERE,E,case,bank,hashes,LINES,full,doc
from runs import TRIALS,sources


def collect(p):
    # Every case has a matched input rail and amplifier line. Weight a copper map by current squared.
    rows=[]
    coefficients=[]
    loss=[]
    wire=[]
    for index,r in enumerate(bank()):
        s=case(index)
        x=full(s)
        w=[s.lands[k]['W'] or 0. for k in p.ids]
        a=np.asarray(w)
        v,b=p.t.apply(s)
        rows.append(dict(index=index,line_V=x['line_V'],mode=x['mode'],fixture=x['fixture'],rectifier=x['auxiliary'],
             part_W=float(a.sum()),copper_W=float(p.t.watt@v),direct_W=float(a@(1.-p.material)),
             input_W=float(a@p.material+p.t.watt@v),output_W=x['output_W']))
        loss.append(w)
        wire.append([b[q.tag][q.key]['W'] or 0. for q in p.t.groups])
        coefficients.append(np.r_[p.material*a,v])
    assert len(rows)==464
    return rows,np.array(coefficients),np.array(loss),np.array(wire)


def source(p,z):
    a=z[:len(p.ids)]
    b=z[len(p.ids):]
    return p.deposit.T@a+p.t.matrix@b


def compress(p,z):
    # The column norm is a watt scale. Scale the copper columns by absolute tile weights.
    scale=np.r_[np.ones(len(p.ids)),np.asarray(abs(p.t.matrix).sum(axis=0)).ravel()]
    a=z*scale
    q,r,order=qr(a.T,mode='economic',pivoting=True,check_finite=True)
    rank=int(np.count_nonzero(abs(np.diag(r))>1.e-11))
    chosen=order[:rank]
    v=solve_triangular(r[:rank,:rank],r[:rank,:]).T
    coef=np.empty_like(v)
    coef[order]=v
    err=np.sum(abs(coef@a[chosen]-a),axis=1)
    assert max(err)<1.e-8 and max(np.sum(abs(coef),axis=1))<100,(rank,err.max())
    return chosen,coef,float(max(err))


def solve_basis(p,chosen,z,rows):
    base=np.empty((len(chosen),p.n))
    for i,index in enumerate(chosen):
        src=source(p,z[index])
        assert min(src)>-1.e-10 and abs(src.sum()-rows[index]['input_W'])<1.e-8
        t,b=p.m.solve(src)
        base[i]=t
        print('envelope.py',p.tag,i+1,len(chosen),int(index),b['iterations'],round(t.max(),2),flush=True)
    return base


def peaks(p,base,c):
    result={}
    # Keep the peak over every cell at every copper depth for each case.
    for tag,b in p.m.net.boards.items():
        tagmax=np.full(len(c),-1.)
        peakid=np.zeros(len(c),dtype=int)
        for level in b.index:
            nodes=level[level>=0]
            for i in range(0,len(nodes),4096):
                k=nodes[i:i+4096]
                val=c@base[:,k]
                assert val.min()>-1.e-5
                ids=val.argmax(axis=1)
                v=val[np.arange(len(c)),ids]
                better=v>tagmax
                peakid[better]=k[ids[better]]
                tagmax[better]=v[better]
        v=int(tagmax.argmax())
        layer,iy,ix=[int(j[0]) for j in np.nonzero(b.index==peakid[v])]
        result[tag]=dict(index=v,C=float(p.air+tagmax[v]),layer=layer,xy_mm=[(ix+.5)*p.h,(iy+.5)*p.h],
            per_case_C=np.around(tagmax+p.air,6).tolist())
    return result


def project(p,rows,z):
    chosen,c,eps=compress(p,z)
    b=solve_basis(p,chosen,z,rows)
    # Check one unselected case at the largest amplification of basis errors and a dissimilar line.
    outside=sorted(set(range(len(z)))-set(chosen.tolist()))
    tests=[max(outside,key=lambda i:sum(abs(c[i]))),outside[len(outside)//3]]
    checks=[]
    for i in sorted(set(tests)):
        d=source(p,z[i])
        t,q=p.m.solve(d)
        ref=c[i]@b
        err=float(max(abs(t-ref)))
        assert err<2.e-4,(i,err)
        checks.append(dict(index=i,max_K=err,direct_residual_W=q['max_residual_W']))
    proj=p.p@b.T
    child=c@proj.T+p.air
    tab={k:c@b[:,i]+p.air for k,i in p.m.chips.items()}
    sink={k:c@b[:,i]+p.air for k,i in p.m.sinks.items()}
    total=c@(b@p.m.net.env)
    errors=[]
    for i,r in enumerate(rows):
        r['j_C']={k:float(v[i]) for k,v in tab.items()}
        r['sink_C']={k:float(v[i]) for k,v in sink.items()}
        r['max_pad_C']=float(child[i].max())
        r['hot_pad']=p.ids[int(child[i].argmax())]
        errors.append(abs(total[i]-r['input_W']))
    assert max(errors)<2.e-6
    result=dict(rank=len(chosen),basis=chosen.tolist(),tests=checks,source_bound_W=eps,
                max_balance_error_W=max(errors),boards=peaks(p,b,c))
    return child,result


def run(folder,pitch,key):
    inputs=sources()+[Path(__file__),E/'loss-rectifier.json']+[E/f'loss-waves-{line:g}-128.json' for line in LINES]
    fingerprint=hashes(inputs)
    p=Problem(folder,pitch,TRIALS[key])
    rows,z,loss,wire=collect(p)
    land,response=project(p,rows,z)
    hot={}
    representative=case(272)
    _,example=p.t.apply(representative)
    for j,ref in enumerate(p.ids):
        high=int(land[:,j].argmax())
        peak=int(loss[:,j].argmax())
        hot[ref]=dict(board=p.names[j][0],max_land_C=float(land[high,j]),temperature_case=high,
                       max_input_W=float(loss[peak,j]) if representative.lands[ref]['W'] is not None else None,power_case=peak if loss[peak,j]>0 else None)
    for keydata in response['boards'].values():
        for r,t in zip(rows,keydata['per_case_C'],strict=True):r['max_board_C']=max(t,r.get('max_board_C',0.))
    j={k:max((r['j_C'][k],r['index']) for r in rows) for k in p.m.chips}
    peak_copper={}
    for i,q in enumerate(p.t.groups):
        pos=int(wire[:,i].argmax())
        peak_copper[q.tag+'/'+q.key]=dict(index=pos if wire[pos,i]>0 else None,W=float(wire[pos,i]) if example[q.tag][q.key]['W'] is not None else None)
    u=sum(max(r['j_C'].values())<=97. for r in rows)
    out=dict(hashes=fingerprint,condition=asdict(p.m.options),mm=pitch,temperature_C=p.air,land=hot,
        worst_junction_C_index=j,under_target=u,target_C=97.,copper=peak_copper,method=response,
        cases=rows,release=False,hardware_verified=False)
    assert hashes(inputs)==fingerprint
    print('results',key,pitch,u,j,response['rank'],response['tests'],flush=True)
    path=E/f'thermal-envelope-{key}-{pitch:g}.json'
    path.write_text(json.dumps(out,allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':
    for arg in sys.argv[2:]:
        opt,h=arg.split(':')
        run(Path(sys.argv[1]),float(h),opt)
        gc.collect()
