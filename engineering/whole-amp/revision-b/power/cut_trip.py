"""Trip the preamp cutoff before the primary opens. Retain body and dark current.
Use the same 235.4 V C28 event as falling_rails.py. Never command a real switch.
"""
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np
import fall_pulse as pulse
from fall_pulse import f,m,op,bias

RUNS=[(0.,True,True,35.),(8.,True,True,35.),(0.,False,True,35.),
      (0.,True,False,35.),(0.,True,True,30.),(8.,True,True,17.5)]


def cutoff(d,when,body):
    # Complete removal of the ideal drive 150 us after the trip request.
    d=m.replace_card(d,'Rcuton',f'Vcuttrip cut_ok 0 PWL(0 1 {when+.00014} 1 {when+.00015} 0)',
        'Bcutgate b_screen cut_i I=V(b_screen,cut_i)*(1e-12+V(cut_ok)^3/12.5)')
    if not body:
        d=m.replace_card(d,'Dcutbody')
    for key in ['Vcuti cut_i post_cut 0','Ccutpar b_screen post_cut 1n','Bcutdark b_screen post_cut']:
        assert d.count(key)==1
    assert d.count('Dcutbody post_cut b_screen')==int(body)
    return d


def assess(t,w,when,body):
    k=t>=bias.FAULT
    t=t[k]
    v=w['b_screen'][k]-w['post_cut'][k]
    j=w['cutoff_ma'][k]/1000.
    on=w['cut_ok'][k]
    assert abs(on[0]-1)<1.e-6 and on[-1]<1.e-6
    cond=on**3/12.5+1.e-12
    mismatch=max(abs(j-v*cond))
    ix=int(np.argmax(abs(j-v*cond)))
    if mismatch>=.1e-3:
        return dict(quality='reject',max_equation_error_A=float(mismatch),at_s=float(t[ix]),
                    current_A=float(j[ix]),expected_A=float((v*cond)[ix]),command=float(on[ix]),
                    vds_V=float(v[ix]))
    off=(t>when+.000151)
    power=np.maximum(0.,v*j)
    rev=v[off]
    current=w['cb506_pass'][k][off]
    return dict(quality='accepted',max_equation_error_A=float(mismatch),vds_V=[float(min(v)),float(max(v))],
        off_min_V=float(min(rev)),body_present=body,feed_min_off_A=float(min(current)),
        switch_peak_W=float(max(power)),off_time_s=float(when+.00015),
        switch_integral_J=float(np.trapezoid(power,t)),max_off_leak_A=float(max(abs(j[off]))),
        post_cut_end_V=float(w['post_cut'][-1]),screen_end_V=float(w['b_screen'][-1]))


def one(folder,args):
    hold,diode,body,step=args
    source=op.idle_only(bias.protected((folder/'basis-235.4.cir').read_text(),hold))
    when=.812 if hold else .8125
    d=cutoff(f.instrument(source,True,diode),when,body)
    d=d.replace('.end\n','.options reltol=0.001\n.end\n')
    d=op.primary(d,'C28 short',when,1.,10.)
    key=dict(held_uF=hold,return_diode=diode,body=body,us=step,end_s=1.8,fixture=bias.fixture_hash(d),
        source=sha256(Path(__file__).read_bytes()+Path(f.__file__).read_bytes()+Path(pulse.__file__).read_bytes()).hexdigest())
    path=folder/('cut-trip-'+sha256(json.dumps(key).encode()).hexdigest()[:18]+'.json')
    if path.exists():
        row=json.loads(path.read_text())
        assert row['key']==key
        return row
    print('start',args,flush=True)
    row=dict(key=key)
    nodes=tuple(dict.fromkeys(bias.SENSE+f.MEASURE+('cutoff_ma','cut_ok')))
    try:
        t,w=f.measured(d,1.8,step/1e6,nodes,diode)
    except bias.IncompleteTransient as exc:
        row['incomplete']=str(exc)[:360]
        print(row['incomplete'],flush=True)
    else:
        assert np.all(np.diff(t)>0) and all(np.isfinite(v).all() for v in w.values())
        row['start']=f.initial(t,w)
        if row['start']['warm_match']:
            row['switch']=assess(t,w,when,body)
            if row['switch']['quality']=='accepted':
                row['observed']=f.observe(t,w,hold,when,diode)
                if diode:row['pulses']=pulse.pulses(t,w)
                print('passage',row['observed']['regulator_V'],row['switch']['off_min_V'],
                      row['switch']['feed_min_off_A'],flush=True)
            else:
                row['rejected']='Current residual at or above 100 uA'
                print('reject',row['switch'],flush=True)
        else:
            row['rejected']='Initial or settled point mismatch'
            print('rejected',row['start']['initial_max_error_V'],flush=True)
    path.write_text(json.dumps(row,allow_nan=False))
    return row


def run(folder):
    rows=[one(folder,args) for args in RUNS]
    out=dict(hardware_verified=False,release=False,events=rows,
        method='C28 short at 0.8 s. Use the previously observed detector times. Complete cutoff drive removal in 150 us. Disconnect the primary in 20 ms. The body-removed control is idealized. No voltage prediction after an absolute limit. Off leakage in the switch record counts only its controlled conductance.',
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(f.__file__),
            Path(pulse.__file__),Path(m.__file__),Path(op.__file__),folder/'us1m']})
    (m.OUT/'cut-trip.json').write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
