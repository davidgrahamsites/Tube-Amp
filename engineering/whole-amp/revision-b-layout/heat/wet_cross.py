"""Compare the same wet level on both local ngspice builds. Retain failed bias trials."""
from pathlib import Path
import platform
import numpy as np
from wet_cell import seed,E,sha

LEVEL=3.75
MAX_GAIN_ERROR=2.e-5
MAX_PORT_ERROR=.0005


def condition(deck,point,command,freeze):
    assert not (freeze and command)
    if command:
        rows=deck.splitlines()
        target,=[l for l in rows if l.startswith('VCTRL target 0 ')]
        port,=[l for l in rows if l.startswith('Vport in 0 DC ')]
        assert port.endswith('AC 1') or port.endswith('AC 0')
        if port.endswith('AC 1'):
            deck=deck.replace(port,port[:-1]+'0').replace(target,target+' AC .01')
    if not freeze:return deck
    # Substitute the independent settled current only for the collector driving ABC.
    # Leave the original input diode mirror and audio feedback in place. The lower
    # bleed current is already allowed for in control_A. Retain test nodes for DC checks.
    skip={'XBI','RBB','QBI','RBE','RRECOV','RABC'}
    lines=deck.strip().splitlines()
    assert lines[-1]=='.end' and skip.issubset({k.split(' ')[0] for k in lines})
    kept=[k for k in lines[:-1] if k.split(' ')[0] not in skip]
    for node in ('be','bo','bbas'):
        kept.append('V'+node+' '+node+' 0 '+str(point['bias'][node]))
    kept.extend(['IABC vp abc DC '+str(point['control_A']),'.end'])
    return '\n'.join(kept)+'\n'


def record(x,point,command=False,freeze=False):
    # Delta is the extra load admittance. Check a separate circuit solve after reconnecting.
    z=x[0]
    a=x[1]
    extra=1/10000.1-1/110000
    inject=-z[:,1,0]*extra/(1+z[:,1,1]*extra)
    trial=z[:,:,0]+inject[:,None]*z[:,:,1]
    actual=a[:,:,0]
    err=float(np.max(abs(trial[:,1:]-actual[:,1:])))
    gain=float(abs(z[49,1,0]))
    target=point['command_V']
    saved=float(point['gain'])
    assert np.isfinite(err) and np.isfinite(gain)
    return dict(level_V=target,stimulus='command' if command else 'audio',freeze=freeze,
            model_gain=gain/(.01 if command else 1.),saved_gain=saved,
            delta_gain=None if command else gain-saved,port_error_V=err,port_within=err<MAX_PORT_ERROR,
            gain_within=None if command or freeze else abs(gain-saved)<MAX_GAIN_ERROR)


def publish(folder,curves,src,fn):
    arch=platform.machine()
    paths=[src,Path(fn),Path(__file__),Path(seed.__file__),Path(seed.cal.__file__),Path(seed.cal.base.__file__),
           Path(seed.cal.base.bias.__file__),E/'reverb-geometry.json']
    info=dict(inputs={p.name:sha(p) for p in paths},runs=curves,platform=arch,release=False,hardware_verified=False)
    from positions import dump
    dump(folder/('wet-response-'+arch+'.json'),info)
