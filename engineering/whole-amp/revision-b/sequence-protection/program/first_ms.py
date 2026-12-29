"""Test the two programming values in the existing 132 V cold-start circuits."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import sys
import divider
from divider import ph,p,np,ARCHIVE,STORE,FALSE,LINES
import startup
from startup import m
import preamp_switch as curve

PLAN={'abrupt':('startup',0),'ramp':('ramped-start',2),'late':('ramped-start',7),
      'absent':('ramped-start',8)}

class Captured(Exception):
    """Stop the dry rebuild exactly before sending a circuit to ngspice."""

def transient(root,tag,preview):
    name,index=PLAN[tag]
    prior=ARCHIVE/f'{name}.json'
    reference=ph.read(prior)['rows'][index]
    job=reference['case']
    assert job['line']==132
    model=root/'us1m'
    assert ph.sha(model)==ph.read(ARCHIVE/'ramped-start.json')['sources']['us1m']
    files=[prior,model,m.legacy.HD/'sources/ATL431A_TRANS.LIB',m.bank.REFERENCE,Path(__file__),
           *[Path(q.__file__)for q in (m,m.bank,m.legacy,startup,curve,divider,startup.tap,m.sp)]]
    out=dict(**FALSE,tag=tag,reference=reference['net_sha256'],original=reference,
             inputs={q.name:ph.sha(q)for q in files})
    assert len(out['inputs'])==len(files)
    apply=startup.modify
    def circuit(raw,settings):
        deck=apply(raw,settings)
        if tag!='abrupt':
            deck=curve.ramp(m.replace_card(deck,'Vcmd','Vcmd cutcmd 0 PWL(0 0 7 0 7.002 1)'))
        assert sha256(deck.encode()).hexdigest()==reference['net_sha256']
        after=deck
        for old,new in LINES:
            assert after.splitlines().count(old)==1
            after=p.parallel.change(after,old,new)
        back=after
        for old,new in LINES:back=p.parallel.change(back,new,old)
        assert back==deck
        out['candidate']=sha256(after.encode()).hexdigest()
        assert out['candidate']!=out['reference']
        if preview:raise Captured()
        return after
    before=startup.analyze
    def measure(result,start,stop,hz):
        before(result,start,stop,hz)
        t=np.asarray(m.sp.vector('time'))
        assert abs(t[-1]-stop)<1.e-8
        out['samples']=len(t)
        mask=t>=start
        if not result['limits_met']:mask &= (t-start)<=result['first_violation_s']
        drop=(np.asarray(m.sp.vector('v(xpre.regin)'))-np.asarray(m.sp.vector('v(pre)')))[mask]
        i=np.asarray(m.sp.vector('@b.xpre.breg[i]'))[mask]
        out['over_13V_A']=float(np.max(abs(i[drop>13])))if any(drop>13)else None
        out['over_13V_samples']=int((drop>13).sum())
        out['drop_at_peak_A_V']=float(drop[np.argmax(abs(i))])
        assert abs(max(abs(i))-result['regulator']['peak_abs_A'])<1.e-8
    with patch.object(startup,'modify',circuit),patch.object(startup,'analyze',measure):
        try:out['actual']=startup.run(job,model)
        except Captured:
            assert preview
            return out
    assert not preview and out['actual']['net_sha256']==out['candidate']
    return out

def verify(root,tag,data):
    spec=transient(root,tag,True)
    assert all(data[k]==v for k,v in spec.items())
    row=data['actual']
    assert row['net_sha256']==data['candidate']and row['case']==data['original']['case']
    assert row['max_port_KCL_A']<2.e-6 and data['samples']>0
    assert row['limits_met']==(row['first_40V_s']is None and row['first_20V_gate_s']is None)
    assert bool(data['over_13V_A']is not None)==bool(data['over_13V_samples'])
    print('first_ms.py',tag,data['samples'],row['limits_met'],row['regulator'],
          row['first_40V_s'],row.get('pre_end_V'),data['over_13V_A'],flush=True)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    root=Path(sys.argv[1])
    for tag in sys.argv[2:]:
        if tag.startswith('--'):continue
        name=f'start-{tag}.json'
        if '--preview'in sys.argv:
            spec=transient(root,tag,True)
            print('first_ms.py dry',tag,spec['reference'][:12],spec['candidate'][:12])
            continue
        if '--check'in sys.argv:data=ph.read(STORE/name)
        else:
            print('first_ms.py start',tag,flush=True)
            data=transient(root,tag,False)
        verify(root,tag,data)
        divider.save(name,data,'--check'in sys.argv)
