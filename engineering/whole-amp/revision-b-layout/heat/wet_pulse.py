"""Measure incremental wet-cell ports with matched positive and negative transient probes."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import platform
import numpy as np
from wet_tone import E,read,fixture,SP,MODES,START,OPTS,sha

SAMPLE=('out','io','bo','be','port','control','in','target')
KEY={n:f'v({n})'for n in SAMPLE}
KEY.update(control='i(v.xota.v3)',port='i(vport)')
RAMP=2.e-6
FLAT=12.e-6
CASES={'coarse':(2.e-7,1.),'fine':(1.e-7,1.),'half':(1.e-7,.5)}


def prepared(q,closed):
    deck=fixture(q)
    if closed:deck=deck.replace('RLOAD out 0 110k','RLOAD out 0 10000.1')
    # Hold the input side of R630 at its measured quiet point. Restore CIN in the frequency response.
    assert deck.count('CIN in acin 1u')==1 and deck.count('RIN acin minus 100k')==1
    deck=deck.replace('CIN in acin 1u\n','').replace('RIN acin minus','RIN in minus')
    lines=[x for x in deck.splitlines() if not x.startswith('.nodeset')]
    assert ' acin ' not in '\n'.join(lines)
    # Keep all other nodeset guesses. Use a single copy of the acin guess only if present.
    import re
    deck=re.sub(r'v\(acin\)=[^ ]+(?= |\n)','',deck)
    return deck.replace('.temp 27','.temp 27\n'+OPTS)


def pulse(deck,mode,a):
    row,=[v for v in deck.splitlines() if v.startswith(MODES[mode][0]+' ')]
    first=row.split(' AC ')[0]
    v=float(first.split()[-1])
    return deck.replace(row,first+f' PULSE({v} {v+a} {START} {RAMP} {RAMP} {FLAT} .05)')


def single(deck,level,step):
    SP.logs.clear()
    SP.load(deck)
    try:
        SP.cmd('save '+' '.join(KEY.values()))
        SP.cmd('optran '+('0 0 0 100n 200u 0'if level<=3.75 else '0 0 0 1u 300u 0'))
        stop=START+.001
        SP.cmd(f'tran {step} {stop} 0 {step}')
        t=np.array(SP.vector('time'))
        assert t[-1]>=stop-1.e-10 and min(np.diff(t))>0
        cols=[np.array(SP.vector(KEY[n])) for n in SAMPLE]
        assert all(q.shape==t.shape and np.isfinite(q).all() for q in cols)
    finally:
        SP.cmd('destroy all')
        SP.cmd('remcirc')
    x=np.arange(-int(round(10.e-6/step)),int(round(.001/step))+1)*step+START
    out=np.array([np.interp(x,t,v) for v in cols])
    return out


def probe(q,closed,mode,condition):
    level=q['command_V']
    base=prepared(q,closed)
    dt,factor=CASES[condition]
    ampl=MODES[mode][1]*factor
    decks=[pulse(base,mode,s*ampl)for s in (1,-1)]
    a,b=[single(d,level,dt)for d in decks]
    pre=int(round(8.e-6/dt))
    bias=np.mean(a[:,:pre],axis=1)
    assert np.max(abs(bias-np.mean(b[:,:pre],axis=1)))<1.e-9
    assert abs(bias[0])<.006 and abs(bias[3]-level)<.002
    assert abs(bias[5]-(q['control_A']if level<=3.75 else 0))<1.e-9
    initial=(a-b)/(2*ampl)
    assert np.max(abs(initial[:,:pre]))<2.e-6
    pos=np.arange(-int(round(10.e-6/dt)),int(round(.001/dt))+1)*dt
    forcing=np.maximum(0.,np.minimum(1.,np.minimum(pos/RAMP,(2*RAMP+FLAT-pos)/RAMP)))
    if mode!='test':
        assert np.max(abs(initial[-2 if mode=='source' else -1]-forcing))<1.e-5
    assert abs(sum(forcing)*dt-(RAMP+FLAT))<1.e-12
    return dict(response=initial[:6],bias=bias,source=forcing,
        decks=[sha256(d.encode()).hexdigest()for d in decks],amplitude=ampl,dt=dt)


def run(folder,mode,dc,job=''):
    src=E/'loss-wet.json'
    q,=[r for r in read(src)['rows'] if r['command_V']==dc]
    stamp={p.name:sha(p) for p in (Path(__file__),src,Path(__file__).with_name('wet_tone.py'))}
    for closed in (False,True):
        for stimulus in ('source','command','test'):
            if stimulus=='test' and closed:continue
            if job and stimulus!=job:continue
            arch=platform.machine()
            target=folder/f'wet-pulse-{arch}-{dc:g}-{mode}-{int(closed)}-{stimulus}.npz'
            if target.exists():
                with np.load(target)as nd:
                    assert json.loads(str(nd['inputs']))==stamp
                continue
            r=probe(q,closed,stimulus,mode)
            y=r['response']
            print('wet_pulse.py',arch,dc,mode,closed,stimulus,'tail',float(np.max(abs(y[:4,-100:]))),
                  'peak',float(np.max(abs(y[:4]))),'bias',r['bias'][:6].tolist(),flush=True)
            temp=target.with_suffix('.part.npz')
            np.savez_compressed(temp,**r,inputs=json.dumps(stamp),arch=arch,closed=closed,port=stimulus,dc=dc)
            temp.replace(target)


if __name__=='__main__':
    for arg in sys.argv[2:]:
        mode,value,*rest=arg.split(':')
        run(Path(sys.argv[1]),mode,float(value),*rest)
