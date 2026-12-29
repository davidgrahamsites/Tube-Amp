"""Linear cold C8 fault. Solve independent RC modes with a piecewise linear supply waveform."""
from itertools import product
from pathlib import Path
import json
import sys
from hashlib import sha256
import numpy as np
from scipy.linalg import eigh
from scipy.signal import lfilter

OUT=Path(__file__).resolve().parents[1]/'evidence'
LABELS=('plate','mid','gain','wiper','grid')
GUARD=json.loads((OUT/'panel.json').read_text())['guard_V']


def modes(fault,active,gain,source='early',r=10000,c=50.e-6,tol=1.):
    # 1 mΩ SPICE faults are represented as ideal shorts here. Collapse nodes explicitly.
    alias={'mid':'plate'} if fault=='C8a' else {'mid':'gain'} if fault=='C8b' else (
          {'gain':'plate'} if fault=='C8' else {})
    if fault not in ('C8a','C8b','C8','intact'):raise ValueError(fault)
    keys=[k for k in LABELS if k not in alias and not (fault=='C8' and k=='mid')]
    if source=='pre':keys.append('early')
    size=len(keys)
    G=np.zeros((size,size))
    C=np.zeros_like(G)
    I=np.zeros(size)
    def add(net,a,b,value):
        z=np.zeros(size)
        for n,k in ((a,1),(b,-1)):
            if n!='0':z[keys.index(alias.get(n,n))]+=k
        net[:]+=value*np.outer(z,z)
    def R(a,b,value):add(G,a,b,1./value)
    if source=='pre':
        R('early','0',r)
        I[keys.index('early')]=1./r
        add(C,'early','0',c)
        R('early','plate',100000)
    else:
        assert source=='early'
        I[0]=1.e-5
        R('plate','0',100000)
    if fault!='C8':
        for a,b in (('plate','mid'),('mid','gain')):
            add(C,a,b,47.e-9*tol)
            R(a,b,1.e11)
        add(C,'mid','0',10.e-12)
        R('plate','mid',22.e6)
        R('mid','0',22.e6)
    R('gain','wiper',max(1,1.e6*(1.-gain)))
    R('wiper','0',max(1,1.e6*gain))
    R('wiper','grid',470000)
    add(C,'wiper','grid',470.e-12)
    R('grid','0',470000)
    if not active:R('grid','0',.05)
    tau,U=eigh(C,G)
    assert np.min(tau)>-1.e-9
    weights=U*(U.T@I)
    dc=np.linalg.solve(G,I)
    assert np.max(abs(weights.sum(1)-dc))<1.e-8
    chosen=[keys.index(alias.get(k,k)) for k in ('gain','wiper','grid')]
    return np.where(tau<1.e-11,0.,tau),weights[chosen],dc[chosen]


def lp(x,dt,tau):
    if tau==0:return x
    delta=dt/tau
    pole=np.exp(-delta)
    mean=-np.expm1(-delta)/delta
    return lfilter([1.-mean,mean-pole],[1.,-pole],x,zi=[-(1.-mean)*x[0]])[0]


def evaluate(vals,dt,kind,level,active,source='early',r=10000,c=50e-6,tol=1.):
    tau,W,dc=modes(kind,active,level,source,r,c,tol)
    if vals is None:
        # Exact response to a step. Include the instant of the step and its long tail.
        t=np.r_[0.,np.geomspace(1.e-11,14.,24000)]
        modes_in=np.array([np.ones_like(t) if a==0 else -np.expm1(-t/a) for a in tau])*GUARD
    else:
        t=np.arange(len(vals))*dt
        modes_in=np.stack([lp(vals,dt,a) for a in tau])
    v=np.einsum('ij,jk->ik',W,modes_in,optimize=False)
    assert np.isfinite(v).all()
    node,i=np.unravel_index(np.argmax(abs(v)),v.shape)
    return dict(source=source,fault=kind,gain=level,channel=active,step_s=dt,
        R17_ohm=r if source=='pre' else None,C12_F=c if source=='pre' else None,C8_scale=tol,
        peak_V=float(abs(v[node,i])),at_s=float(t[i]),node=['gain','wiper','grid'][node],
        grid_V=float(np.max(abs(v[2]))),end_V=float(max(abs(v[:,-1]))),
        steady_step_V=float(max(abs(dc))*GUARD))


def ideal():
    prior=json.loads((OUT/'drive-faults.json').read_text())
    records={}
    for row in prior['rows']:
        if row['cold'] and row['fault'] in ('C8','C8a','C8b'):
            k=(row['fault'],row['knobs'][0],row['active'])
            records[k]=row
    assert len(records)==18
    direct=[]
    for key,row in sorted(records.items()):
        q=evaluate(None,0.,*key)
        q.update(spice_peak_V=row['peak_V'],difference_V=abs(q['peak_V']-row['peak_V']))
        direct.append(q)
    residual=max(q['difference_V'] for q in direct)
    print('solver check',residual,flush=True)
    assert residual<.12
    filtered=[]
    for fault,level,active,rc,film in product(('C8a','C8b','C8','intact'),(0.,.25,.5,.75,1.),
        (True,False),((9900,45e-6),(10000,50e-6),(10100,55e-6)),(.95,1.,1.05)):
        if fault=='C8' and film!=1.:continue
        filtered.append(evaluate(None,0.,fault,level,active,'pre',*rc,film))
    for name in ('C8','C8a','C8b','intact'):
        print(name,max(q['peak_V'] for q in filtered if q['fault']==name),flush=True)
    return direct,filtered


def replay(folder):
    traces=json.loads((OUT/'panel-rails.json').read_text())['rows']
    assert len(traces)==7
    groups=[]
    for item in traces:
        line=item['mains_V']
        with np.load(folder/('rails-'+str(line)+'.npz'),allow_pickle=False) as a:
            assert json.loads(str(a['record']))==item
            time=a['time']
            voltage=a['early']
            assert sha256(time.tobytes()+a['pre'].tobytes()+voltage.tobytes()).hexdigest()==item['waveform']
            assert len(time)==item['samples'] and min(np.diff(time))>0
            assert abs(time[-1]-14.)<1.e-7
        rows=[]
        for dt in (.0002,.00005):
            t=np.arange(round(14./dt)+1)*dt
            x=np.interp(t,time,voltage)
            error=float(max(abs(voltage-np.interp(time,t,x))))
            allcases=[evaluate(x,dt,*args) for args in product(('C8','C8a','C8b','intact'),(0.,.5,1.),(True,False))]
            rows.append(dict(dt=dt,max_interpolation_error_V=error,cases=allcases))
        delta=max(abs(u['peak_V']-v['peak_V']) for u,v in zip(rows[0]['cases'],rows[1]['cases']))
        assert delta<.01
        groups.append(dict(line_V=line,rail_hash=item['waveform'],max_delta_V=delta,grids=rows))
        print(line,delta,max(v['peak_V'] for v in rows[1]['cases'] if v['fault']!='C8'),flush=True)
    return groups


if __name__=='__main__':
    direct,filtered=ideal()
    out=dict(hardware_verified=False,original=direct,filtered=filtered,
        method='Cold V2, no grid conduction. Compare an ideal source directly on B_EARLY with the same step through R17 and C12. Sweep low, nominal and high RC time constants and both film extremes. The loaded startup replay imposes the already solved B_EARLY waveform. It does not add R17 or C12 again. Only one fault at a time. No hot restart or stored charge.')
    if len(sys.argv)>1:out['replayed']=replay(Path(sys.argv[1]))
    if len(sys.argv)>1 or not (OUT/'drive-start.json').exists():
        (OUT/'drive-start.json').write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')
