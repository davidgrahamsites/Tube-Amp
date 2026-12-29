"""Check the detector, its archive adapter and the two acquisition paths. No solver runs."""
from pathlib import Path
import sys
import math
import json
import account as a
from account import ph,np,o,pilot
import floor
import edge_timing as timing

def synthetic():
    # The first half-window and the last half-window are separated during the
    # original sequence. A copy that joins the end to the start exposes a trip.
    split=12800
    q=np.zeros(o.K+3*split)
    q[o.K:o.K+320]=q[-320:]=.6**2
    tag=o.check(q,split,50)
    assert tag['observed']['fast_A']<o.FAST and abs(tag['replay']['fast_A']-.6)<1.e-10
    assert o.flags(o.LIMITS)==list(o.LIMITS)
    assert o.flags({k:math.nextafter(v,0.)for k,v in o.LIMITS.items()})==[]
    # An extra 1 ms cannot hide a crossing at the end.
    quiet=o.check(np.r_[np.full_like(q,.2**2),np.full(32,2.5**2)],split,60)
    assert quiet['extra_fast_A']>=o.FAST and quiet['first_fast_sample']>=3*split
    for bad in [q[:-1],-q,np.r_[q[:-1],np.nan]]:
        try:o.check(bad,split,50)
        except AssertionError:continue
        raise AssertionError('Invalid forcing accepted')
    tests=timing.positions(400,32,0.)
    assert all(r['width']==3200 and r['interior_recovery']==9600 and r['last_usable']==9624 for r in tests)
    assert [r['width']for r in timing.positions(400,32,timing.EDGE)]==[3202,3201]
    return dict(seam_actual_A=tag['observed']['fast_A'],seam_held_A=tag['replay']['fast_A'],
            negative_checks=3,tail_crossing=True,includes_equality=True)

def transport(root,label):
    # Synthetic sine and three known DC test currents. This is a software test.
    cfg=a.fixture(root,label)
    at=np.fromstring(cfg['command'].split('PWL(')[1][:-1],sep=' ').reshape(-1,2)
    stop=cfg['stop_s']
    t=np.unique(np.r_[np.linspace(0,stop,round(stop*256000)+1),at[:,0]])
    def signal(key):
        if key=='v(envelope)':return np.interp(t,*at.T)
        if key=='v(heater)':return 6.*np.sin(2*np.pi*cfg['base']['line_hz']*t)
        if key=='v(speaker)':return 20.*np.sin(2*np.pi*1000*t)
        return np.full_like(t,{'v(htct)':-.02,'i(vt)':.1,'i(va)':.09,'i(vb)':.1}[key])
    m=pilot.capture(t,signal,cfg)
    s=a.power(cfg)
    assert abs(s['mean_window_W']-25)<.003
    assert max(x['THD2_10_percent']for x in cfg['windows'])<.000001
    r=cfg['base']['ohms']
    assert abs(s['pre_HV_W']-(r['Rt']*.1**2+r['Ra']*.09**2+r['Rb']*.1**2))<1.e-10
    ms=cfg['period_ms']
    archive=o.records()[cfg['base']['line'],ms]
    data=o.data(**m,ms=ms,hz=cfg['base']['line_hz'],archive=archive,extra=cfg['extra_samples'])
    assert all(not d['direct_flags'] and not d['replay_flags']for d in data.values())
    assert all(len(d['histories'])==4 and d['histories'][0]['extra_samples']==cfg['extra_samples']for d in data.values())
    return dict(sine_W=s['mean_window_W'],balance_A=cfg['current_error_A'],adc_samples=round(stop*o.RATE))

def archive_copies(root):
    residual=0.
    count=0
    for (_,ms),old in o.records().items():
        channels,_=floor.load(root,old)
        split=ms*o.RATE//1000
        for tag in old['options'].values():
            for row,prior in zip(channels,tag['trials'],strict=True):
                q=floor.channel(row,tag['gain'])
                fake=np.r_[q[:o.K],np.tile(q[o.K:o.K+split],3)]
                ans=o.check(fake,split,old['frequency_Hz'])
                trial=[abs(v-u)for v,u in zip(ans['openings_A'],prior['openings_A'],strict=True)]
                trial.append(abs(max(ans['fixed_A'])-prior['periodic_opening_A']))
                target=max(prior['periodic_slow_A'],prior['first_slow_A'])
                trial.append(abs(ans['replay']['slow_A']-target))
                assert max(trial)<1.e-10
                count+=1
                residual=max(residual,max(trial))
    assert count==112
    return dict(histories=count,max_error_A=residual)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    root=Path(sys.argv[1])
    result=dict(**a.FALSE,source=ph.sha(Path(__file__)),synthetic=synthetic(),
        adapter={label:transport(root,label)for label in pilot.TESTS},held=archive_copies(root))
    dest=a.STORE/'tests.json'
    if '--check'in sys.argv:assert result==ph.read(dest)
    else:dest.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print('unit_checks.py',result)
