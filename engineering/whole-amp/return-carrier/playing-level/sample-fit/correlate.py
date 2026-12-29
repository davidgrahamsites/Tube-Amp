"""Check the passive reduction and holdout residuals against independent records."""
from observations import (np,HERE,SWEEP,RAMP,REF,LO,HOLD,KEYS,digest,records,readings,
                          response,residual,select,fit)
import json
import math
E=HERE/'evidence'


def independent(p,hz,ext):
    # Refer both probe configurations to one volt at the load. Do not use the divider.
    n,c,ll,lm,*loss=p
    s=2j*math.pi*hz
    yp=1e-7+s*20e-12
    out=[]
    for at_input in (True,False):
        y=1/49700.+s*(c+ext)*1e-9+(0 if at_input else yp/2)
        v=(1+164.2*y)/n
        i=n*y+v/(s*lm)+sum(v/(r+s*l) for r,l in zip(loss[::2],loss[1::2]))
        vi=v+i*(.6+s*ll*1e-6)
        vs=vi+50*(i+(vi*yp if at_input else 0))
        out.append(.2*abs((vi if at_input else 1)/vs))
    return out


def summary():
    obs=readings()
    used=select(obs)
    assert used.sum()==21 and len(set(obs[~used,0]))==10
    ramp=records(RAMP)
    assert len(ramp)==len({q['step'] for q in ramp})==35
    assert all(abs(float(q['gain'])-float(q['vout_rms'])/float(q['vin_rms']))<1e-9 for q in ramp)
    assert {int(q['hz']) for q in ramp}=={20,40,82,200,1000}
    points=[]
    for name,order,ext in [('nominal',None,2.7),('earlier',None,2.7),('plain',0,2.7),
                           ('single',1,2.7),('double',2,2.7),('meter',2,2.57)]:
        p=(REF if name=='nominal' else LO) if order is None else fit(obs[used],ext,order)
        assert all(z>0 and math.isfinite(z) for z in p)
        check=np.array([independent(p,f,ext) for f in obs[:,0]])
        assert np.max(abs(check-response(p,obs[:,0],ext)))<1e-11
        train=residual(p,obs[used],ext)
        test=residual(p,obs[~used],ext)
        gains=[]
        for row in ramp:
            f=int(row['hz'])
            vin,vout=independent(p,f,ext)
            predicted=vout/vin
            actual=float(row['gain'])
            gains.append(dict(step=row['step'],hz=f,gain=actual,predicted=predicted,
                              delta_dB=20*math.log10(predicted/actual)))
        table=[]
        for q,v,r,use in zip(obs,check,residual(p,obs,ext),used):
            table.append(dict(hz=q[0],fit_row=bool(use),vin_Vpp=v[0],vout_Vpp=v[1],
                         input_dB=r[0],output_dB=r[1],gain_error_dB=r[1]-r[0]))
        nms=KEYS+('loss1_ohm','loss1_H','loss2_ohm','loss2_H')
        points.append(dict(name=name,assumed_ext_nF=ext,parameters=dict(zip(nms,p)),
                           train_rms_dB=np.sqrt(np.mean(train**2,axis=0)).tolist(),
                           held_rms_dB=np.sqrt(np.mean(test**2,axis=0)).tolist(),
                           max_held_dB=float(np.max(abs(test))),levels=gains,sweep=table))
    assert points[-2]['max_held_dB'] < points[-3]['max_held_dB'] < points[-4]['max_held_dB']
    return dict(source_sha256={a.name:digest(a) for a in (SWEEP,RAMP)},
                fitted_rows=int(used.sum()),held_rows=int((~used).sum()),models=points,
                hardware_verified=False,release=False)


if __name__=='__main__':
    import sys
    assert __debug__ and sys.argv[1:] in (['--save'],['--check'])
    d=summary()
    path=E/'fit.json'
    if sys.argv[1]=='--save':
        path.write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
    assert d==json.loads(path.read_text())
    for p in d['models']:
        row=next(q for q in p['sweep'] if q['hz']==20000)
        err=[abs(q['delta_dB']) for q in p['levels']]
        print(p['name'],'20k',row['vin_Vpp'],row['vout_Vpp'],'gain dB',round(row['gain_error_dB'],4),
              'held max', round(p['max_held_dB'],4),'35 max',round(max(err),4))
