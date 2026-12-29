"""Separate command-marker timing from the nonlinear comparison. No contact control."""
from pathlib import Path
import json
import sys
import math
import account as a
from account import np,ph,o
N=o.N
RATE=o.RATE
EDGE=.00004
REQUIRED=ph.win.inhibit.MIN_RECOVERY

def source_change(low,high,vpk):
    """Move only the falling ramp earlier by its own length around a 1 kHz zero."""
    before=(high**2-low**2)*(.1-EDGE)+2*EDGE*((high**2+high*low+low**2)/3-low**2)
    difference=(high**2-low**2)*EDGE
    # Difference of the two squared pickup waveforms over the two 40 us intervals.
    def integrate(n):
        x,w=np.polynomial.legendre.leggauss(n)
        u=EDGE*(x+1)/2
        ramp=(high-low)*u/EDGE
        value=high**2-(low+ramp)**2+(high-ramp)**2-low**2
        return float(vpk**2*EDGE/2*(w@(np.sin(2000*np.pi*u)**2*value)))
    area=integrate(16)
    assert abs(integrate(8)-area)<1.e-19 and 0<area<vpk**2*difference
    return dict(envelope_excess_s=before,envelope_reduction_s=difference,
        envelope_reduction_percent=100*difference/before,pickup_reduction_V2s=area)

def positions(ms,extra,edge):
    split=ms*RATE//1000
    assert edge in (0.,EDGE)
    result=[]
    for phase in (0.,.5):
        # Mark the request from nominal onset through the first baseline sample.
        # The actual converter has separately modeled filtering and delay.
        width=math.ceil(N+edge*RATE-phase)
        first=np.flatnonzero((np.arange(N+4)+phase)/RATE>=.1+edge)[0]
        assert int(first)==width
        gap=split-width
        last=gap+extra-ph.SKEW
        result.append(dict(phase=phase,width=width,interior_recovery=gap,last_usable=last,
                      meets_width=width==N,meets_recovery=min(last,gap)>=REQUIRED))
    return result

def build(root):
    out=[]
    for label in a.LABELS:
        meta=a.fixture(root,label)
        ms,extra=meta['period_ms'],meta.get('extra_samples',0)
        points=np.fromstring(meta['command'].split('PWL(')[1][:-1],sep=' ').reshape(-1,2)
        low,high=points[3,1],points[4,1]
        for j,at in enumerate(meta['schedule_s']):
            times,amplitudes=points[3+4*j:7+4*j].T
            assert np.allclose(times,[at,at+EDGE,at+.1,at+.1+EDGE],rtol=0,atol=1.e-14)
            assert np.allclose(amplitudes,[low,high,high,low],rtol=0,atol=1.e-14)
        whole=positions(ms,extra,EDGE)
        nominal=positions(ms,extra,0.)
        assert all(x['meets_width'] and x['meets_recovery'] for x in nominal)
        assert all(not x['meets_width']for x in whole)
        out.append(dict(label=label,fixture=meta['fixture'],ms=ms,extra_samples=extra,command_marker=nominal,
            include_full_fall=whole,correction=source_change(float(low),float(high),meta['source_Vpk'])))
    assert positions(400,0,0.)[0]['last_usable']==9592
    return dict(**a.FALSE,rate_Hz=RATE,width=N,required_recovery=REQUIRED,
        fall_s=EDGE,uncertain_edge_samples=ph.SKEW,sources={p.name:ph.sha(p)for p in
          (Path(__file__),Path(ph.win.inhibit.__file__),Path(ph.offline.__file__))},trials=out,
        note='The direct circuits retain the original edge times. An earlier fall is an input calculation only.')

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    rows=build(Path(sys.argv[1]))
    dest=a.STORE/'edges.json'
    if '--check'in sys.argv:assert ph.read(dest)==rows
    else:dest.write_text(json.dumps(rows,indent=1,allow_nan=False)+'\n')
    for z in rows['trials']:print(z['label'],z['correction'],z['include_full_fall'][0])
