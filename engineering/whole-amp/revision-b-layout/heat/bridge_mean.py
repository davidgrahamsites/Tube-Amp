"""Recompute D201 through D204 tab heat using the time integral of reverse voltage."""
from pathlib import Path
import sys
import gc
import numpy as np
import bridge_tab as prior
from bridge_tab import E,D,RJC,LEAK,TRIALS,bank,source,collect,Problem,cathodes,dump,hashes
from paths import read

OLD=E/'bridge-tab.json'
CAPTURE=E/'bridge-reverse.json'
LABELS=('higher_forward','mean_at_2mA','mean_at_6p4mA','peak_at_2mA','peak_at_6p4mA')
FULL=('target:1','shielded:1','target:0.5','shielded:0.5')


def files():
    return [*prior.sources(),*map(Path,(__file__,prior.__file__)),OLD,CAPTURE,
          E/'loss-rectifier.json',prior.HERE/'envelope.py',prior.HERE/'bridge_reverse.py',
          *(E/f'loss-waves-{v:g}-128.json'for v in prior.LINES)]


def data():
    x=bank()
    record=read(CAPTURE)
    y=record['cases']
    assert not record['hardware_verified'] and not record['release']
    assert len(x)==len(y)==464
    for i,(p,q)in enumerate(zip(x,y)):
        assert p['index']==q['index']==i and q['digest']==p['model_hash']
        assert set(q['diodes'])==set(p['diode'])==set(D)
    def column(k):
        return np.array([[q['diode'][r][k]for r in D]for q in x])
    def measured(k):
        return np.array([[q['diodes'][r][k]for r in D]for q in y])
    peak=column('reverse_steady_V')
    mean=measured('average_reverse_V')
    assert abs(peak-measured('peak_reverse_V')).max()<.002
    assert np.all(peak>=mean) and np.all(mean>0)
    assert np.all(measured('trap_reverse_V')>=mean-1.e-9)
    steady=column('steady_W')
    formula=.435*column('mean_A')+.019*column('rms_A')**2
    high=np.maximum(steady,formula)
    trials=np.stack([high,high+mean*LEAK[1],high+mean*LEAK[2],high+peak*LEAK[1],high+peak*LEAK[2]])
    controls=np.all((high>=steady)&(high>=formula))
    assert controls and (mean*LEAK[-1]).max()<(peak*LEAK[-1]).max()
    def maximum(a,units):
        i,j=map(int,np.unravel_index(a.argmax(),a.shape))
        return dict(value=float(a[i,j]),unit=units,ref=D[j],index=i)
    startup={k:maximum(measured(k),unit) for k,unit in [
                     ('first_peak_A','A'),('first_100ms_A2s','A2 s'),('peak_10ms_A2s','A2 s')]}
    w=.435*measured('charge_C')+.019*measured('first_100ms_A2s')
    assert w.min()>0
    startup['forward_formula_first_100ms_J']=maximum(w,'J')
    result=dict(average_reverse_V=maximum(mean,'V'),peak_reverse_V=maximum(peak,'V'),
        mean_thermal_W=maximum(mean*LEAK[2],'W'),peak_thermal_W=maximum(peak*LEAK[2],'W'),
        forward_W=maximum(high,'W'),over_70V=int((peak>70).sum()),startup=startup)
    return steady,trials,mean,peak,result


def basis(p):
    rows,z,_,_=collect(p)
    tab,pads=cathodes(p)
    u=np.array([p.m.solve(t)[0]for t in tab])
    theta=u@tab.T
    assert np.max(abs(theta-theta.T))<1.e-5 and np.linalg.eigvalsh(theta).min()>0
    d=[p.ids.index(k)for k in D]
    return rows,z,d,tab,theta,u,pads


def calculate(folder,key):
    stamp=hashes(files())
    old=read(OLD)
    assert all(stamp[k]==v for k,v in old['inputs'].items())
    opt,pitch=key.split(':')
    base=old['models'].get(opt+'-'+pitch)
    steady,trials,mean,peak,inputs=data()
    p=Problem(folder,float(pitch),TRIALS[opt])
    assert p.air==70.
    rows,z,d,tab,theta,u,pads=basis(p)
    assert np.max(abs(z[:,d]-p.material[d]*steady))<1.e-8
    z[:,d]=0.
    other=z@np.vstack([p.deposit@u.T,p.t.matrix.T@u.T])
    if base:
        assert np.max(abs(theta-np.array(base['theta_tab_K_W'])))<1.e-4
    trials_out={}
    estimates=[]
    for j,(name,watts)in enumerate(zip(LABELS,trials)):
        tabs=p.air+other+watts@theta.T
        dies=tabs+RJC*watts
        estimates.append(dies)
        idx,which=map(int,np.unravel_index(dies.argmax(),dies.shape))
        if base and j in (0,3,4):
            control=base['peak_trials'][{0:2,3:3,4:4}[j]]
            assert abs(control['maximum_C']-dies[idx,which])<1.e-4
        rec=dict(index=idx,ref=D[which],line_V=rows[idx]['line_V'],mean_reverse_V=float(mean[idx,which]),
            peak_reverse_V=float(peak[idx,which]),loss_W=float(watts[idx,which]),tab_C=float(tabs[idx,which]),
            junction_C=float(dies[idx,which]),over_125=int((dies.max(axis=1)>125).sum()),
            over_150=int((dies.max(axis=1)>150).sum()),all_four_W=float(watts[idx].sum()),
            highest_W=float(watts.max()),above_125=[k for k in range(len(rows))if max(dies[k])>125])
        if j in (0,2,4):
            direct=source(p,z[idx])+tab.T@watts[idx]
            field,balance=p.m.solve(direct)
            err=abs(p.air+tab@field-tabs[idx]).max()
            assert err<1.e-4 and abs(balance['error_W'])<1.e-6
            rec.update(direct_error_K=float(err),balance_W=float(balance['error_W']))
        trials_out[name]=rec
    die=np.array(estimates)
    assert np.all(die[2]>=die[0]) and np.all(die[4]>=die[2])
    # Constant current that would raise the first die to the 125 C comparison.
    unit=mean@(theta+np.eye(4)*RJC).T
    assert unit.min()>0
    ceiling=(125.-die[0])/unit
    i,j=map(int,np.unravel_index(ceiling.argmin(),ceiling.shape))
    gap=dict(current_A=float(ceiling[i,j]),ref=D[j],index=i,base_C=float(die[0,i,j]),rise_K_A=float(unit[i,j]))
    assert abs(die[0,i,j]+unit[i,j]*ceiling[i,j]-125)<1.e-8
    result=dict(inputs=stamp,mode=opt,pitch_mm=float(pitch),tabs=pads,theta_K_W=theta.tolist(),cases=len(rows),
      electrical=inputs,source=prior.DOC,comparisons=trials_out,constant_at_125=gap,
      worst_difference_K=float(np.max(die[4]-die[2])),repeated_peak_checked=bool(base),
      method='Apply identical constant reverse currents only when the measured die voltage is negative. Compare with the same currents times the peak reverse voltage. Preserve higher forward loss for each diode. Deposit full loss at each tab. Keep the startup integral separate. Use pulsed data as sensitivity only. No temperature-dependent leakage, transient junction, switching energy, manufacturing tolerance or hardware test.',
      hardware_verified=False,release=False)
    assert stamp==hashes(files())
    dump(E/f'bridge-mean-{opt}-{pitch}.json',result)
    print('bridge_mean.py',key,[round(r['junction_C'],4)for r in trials_out.values()],gap,flush=True)


def check(key):
    dest=E/('bridge-mean-'+key.replace(':','-')+'.json')
    d=read(dest)
    assert d['inputs']==hashes(files())and d['electrical']==data()[-1]
    assert not d['hardware_verified'] and not d['release']
    q=d['comparisons']
    assert tuple(q)==LABELS and d['cases']==464
    for k,r in q.items():
        assert abs(r['tab_C']+r['loss_W']*RJC-r['junction_C'])<1.e-9
        assert r['over_125']==len(r['above_125']) and 0<=r['over_150']<=r['over_125']
        if k in (LABELS[0],LABELS[2],LABELS[4]):
            assert r['direct_error_K']<1.e-4 and abs(r['balance_W'])<1.e-6
    g=d['constant_at_125']
    assert abs(g['base_C']+g['current_A']*g['rise_K_A']-125.)<1.e-8


if __name__=='__main__':
    for key in sys.argv[2:]:
        if key=='--check':continue
        assert key in FULL
        if '--check'not in sys.argv:calculate(Path(sys.argv[1]),key)
        check(key)
        gc.collect()
