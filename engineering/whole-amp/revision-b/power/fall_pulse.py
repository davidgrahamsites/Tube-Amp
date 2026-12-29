"""Test the B_PRE reverse-current interval. Compare Gear orders and a later bias collapse."""
from pathlib import Path
import sys
import json
from hashlib import sha256
import numpy as np
import falling_rails as f
from falling_rails import op,bias,m


def envelope(t,y,level):
    # Linear interpolation on each native time step. Count both directions.
    a=y[:-1]-level
    b=y[1:]-level
    weight=(a>=0).astype(float)
    jump=(a>=0)!=(b>=0)
    weight[jump]=np.maximum(a[jump],b[jump])/abs(a[jump]-b[jump])
    indices=np.flatnonzero(y>=level)
    return dict(above_s=float(np.dot(weight,np.diff(t))),
        first_sample_s=float(t[indices[0]]) if len(indices) else None,
        last_sample_s=float(t[indices[-1]]) if len(indices) else None,
        ends_above=bool(y[-1]>=level))


def pulses(t,w):
    k=t>=bias.FAULT
    z=t[k]
    i=w['xpre.reverseamp'][k]
    p=680.*w['cb506_pass'][k]**2
    d=w['cb506_regdiff'][k]
    return dict(feed={str(level):envelope(z,p,level) for level in (.25,.5,1.,1.5)},
        diode={str(level):envelope(z,i,level) for level in (.001,.01,.025,.040)},
        final_diode_A=float(i[-1]),final_feed_W=float(p[-1]),final_diff_V=float(d[-1]),
        peak_power_s=float(z[p.argmax()]),peak_current_s=float(z[i.argmax()]),
        total_charge_C=float(np.trapezoid(np.maximum(0.,i),z)))


def execute(folder,hold,us,order,rel,end,backup):
    source=op.idle_only(bias.protected((folder/'basis-235.4.cir').read_text(),hold))
    d=f.instrument(source,backup,True)
    when=.812 if hold else .8125
    if order!=2 or rel!=.0005:
        controls=f'reltol={rel}' if order==2 else f'reltol={rel} method=gear maxord={order}'
        d=d.replace('.end\n',f'.options {controls}\n.end\n')
    d=op.primary(d,'C28 short',when,1.,10.)
    args=dict(hold_uF=hold,us=us,gear=order,rel=rel,end_s=end,backup=backup,
              fixture=bias.fixture_hash(d),hash=sha256(Path(__file__).read_bytes()+Path(f.__file__).read_bytes()).hexdigest())
    name=folder/('duration-'+sha256(json.dumps(args).encode()).hexdigest()[:18]+'.json')
    if name.exists():
        row=json.loads(name.read_text())
        assert row['settings']==args
        return row
    print('test',hold,us,order,rel,end,backup,flush=True)
    row=dict(settings=args)
    try:
        t,w=f.measured(d,end,us/1.e6,tuple(dict.fromkeys(bias.SENSE+f.MEASURE)),True)
    except bias.IncompleteTransient as e:
        print('incomplete',str(e)[:100],flush=True)
        row['incomplete']=str(e).split(' s:')[0]
    else:
        assert np.all(np.diff(t)>0) and all(np.all(np.isfinite(v)) for v in w.values())
        row['start']=f.initial(t,w)
        if row['start']['warm_match']:
            row.update(observed=f.observe(t,w,hold,when,True),pulses=pulses(t,w))
            print('result',row['observed']['regulator_V'],row['observed']['source_R']['peak_W'],
                  row['pulses']['feed']['1.0']['above_s'],row['pulses']['final_diode_A'],flush=True)
        else:
            row['rejected']='Initial or prefault mismatch'
    name.write_text(json.dumps(row,allow_nan=False))
    return row


def run(folder):
    tests=[(0.,35.,2,.001,1.8,True),(0.,35.,1,.001,1.8,True),(0.,17.5,1,.001,1.8,True),
           (0.,25.,2,.0005,1.8,True),(0.,25.,1,.001,1.8,False),
           (8.,35.,1,.001,6.,True),(8.,35.,2,.001,6.,True)]
    z=np.array([0.,1.,2.,5.])
    assert abs(envelope(z,np.array([0.,2.,2.,0.]),1.)['above_s']-3.)<1.e-9
    records=[execute(folder,*c) for c in tests]
    out=dict(hardware_verified=False,release=False,records=records,
        method='Replay falling_rails.py at 235.4 V. Use a single US1M from B_PRE to REGIN. Interpolate threshold crossing times between native samples. Times in seconds from simulation start. Feed thresholds in W. Diode thresholds in A.',
        sources={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(f.__file__),
            Path(op.__file__),Path(bias.__file__),Path(m.__file__),folder/'us1m')})
    assert len(records)==7 and 'observed' in records[0]
    (m.OUT/'reversal-duration.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
