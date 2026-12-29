"""Test falling rails with a second integration method. Preserve failed time points and states."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import json
import re
import numpy as np
import screen_ramp as ramp
import action_review as review
from screen_ramp import actions,scr,E,read,sha

TRACE=actions.trace
CIRCUIT=actions.circuit
OLD='method=gear maxord=2'
NEW='method=trap maxord=1'
EXTRA=('xpre.g','xpre.g2','xpre.mid','xpre.s','xpre.gref','xpre.gref2','xpre.adj','b_early')


def alternatives(src,command,when,timing):
    original=CIRCUIT(src,command,when,timing)
    revised=original.replace(OLD,NEW)
    assert revised.count(NEW)==2 and OLD not in revised and revised.replace(NEW,OLD)==original
    return revised


def metrics(t,w,command):
    """Retain diagnostic samples at the end of the trace, even if the longer run stopped."""
    t0=command+.18
    assert t[-1]>=t0
    assert np.all(np.diff(t)>0.)
    k=t>=command
    selected=t>=t0
    late=t>=t[-1]-.0001
    r1,r2=1620.,1944.
    i2=(w['dump_middle']-w['scr_off'])/r2
    diode=w['reverse']
    gate=w['xpre.g']-w['xpre.mid']
    gate2=w['xpre.g2']-w['xpre.s']
    pre=w['b_pre']
    rail=w['b_screen']
    main=w['b_main']
    port=w['post_cut']
    states=dict(screen_V=rail,bank_V=main,preamp_V=pre,early_V=w['b_early'],post_cut_V=port,grid_V=w['bias_grid'],
        protected_V=w['bias_out'],monitor_V=w['screen_mon'],screen_output_V=w['screen_limited'],
        regulator_V=w['xpre.regin']-pre,reference1_V=w['xpre.gref']-pre,reference2_V=w['xpre.gref2']-pre,
        gate1_V=gate,gate2_V=gate2,adjust_V=pre-w['xpre.adj'],body_forward_V=port-rail,reverse_A=diode,
        dump_2_A=i2,pass_W=w['pass_heat'])
    def span(a,b):return [float(min(a[b])),float(max(a[b]))]
    def sample(n):
        return {key:float(np.interp(n,t,x)) for key,x in states.items()}
    def first(expr):
        j=np.flatnonzero(expr&k)
        return float(t[j[0]]) if j.size else None
    x,y=actions.loss.cut(t,i2**2*r2,t0,t[-1])
    return dict(end_s=float(t[-1]),at_compare=sample(t0),at_end=sample(t[-1]),late_samples=int(sum(selected)),
       min_step_s=float(np.min(np.diff(t[late]))),ranges={key:span(a,selected) for key,a in states.items()},
       last_100us={key:span(a,late) for key,a in states.items()},
       post_cut_above_rail_s=first(port>=rail),regulator_reverses_s=first(w['xpre.regin']<pre),
       reverse_above_1mA_s=first(diode>.001),later_dump_2_J=float(np.trapezoid(y,x)))


def run(folder,idx,us,method,preview=False):
    assert idx in (3,12) and us in (35.,17.5) and method in ('gear','euler')
    target=E/f'pin-tail-{idx}-{method}-{us:g}.json'
    orig=E/review.name('ramp',idx,34,'fast',us)
    if target.exists() and not preview:
        d=read(target)
        assert d['hashes'][Path(__file__).name]==sha(__file__)
        return d
    attempts=[]
    def record(deck,step,nodes):
        cmd=float(next(x for x in deck.splitlines() if x.startswith('Vcuttrip ')).split()[5])-.00014
        digest=actions.bias.fixture_hash(deck)
        physical=actions.bias.fixture_hash(deck.replace(NEW,OLD))
        t,w,reason=TRACE(deck,step,tuple(dict.fromkeys(nodes+EXTRA)))
        d=dict(deck=digest,gear_identity=physical,reason=reason,command_s=cmd,samples=len(t),end_s=float(t[-1]))
        if t[-1]>=cmd+.18:
            d['history']=metrics(t,w,cmd)
            d['sensed']=actions.proposal.pickup(t,w,cmd,34)
        attempts.append(d)
        return t,w,reason
    problem=None
    result=None
    circuit=alternatives if method=='euler' else CIRCUIT
    with TemporaryDirectory(dir=folder) as temp,patch.object(actions,'E',Path(temp)), \
      patch.object(actions,'trace',record),patch.object(actions,'circuit',circuit), \
      patch.object(scr,'build',ramp.finite),patch.object(scr,'dissipation',ramp.measure):
        if preview:
            return actions.run(folder,idx,34,'fast',us,True)
        try:result=actions.run(folder,idx,34,'fast',us)
        except (AssertionError,ValueError) as exc:
            import traceback
            problem=traceback.format_exc()[-800:]
    assert attempts
    base=read(orig)
    assert base['case_index']==idx and base['step_us']==us and not base['release']
    assert attempts[0]['gear_identity']==base['attempts'][0]['fixture']
    identity=attempts[-1]['gear_identity']==base['attempts'][-1]['fixture']
    comparison=None
    if result is not None:
        assert result['attempts'][-1]['fixture']==attempts[-1]['deck']
        assert result['hardware_verified'] is False and result['release'] is False
        final=attempts[-1]
        cmd=max(final['sensed'].values())
        short=review.recording(result['comparison'],cmd,cmd+.18,idx,34,'fast','ramp')
        ref=review.examine(base,'ramp',idx,34,'fast',us)['comparison']
        comparison=dict(plate_change_W=short['plate_W']-ref['plate_W'],
          peak_change_W=short['peak_W']-ref['peak_W'],energy_change_J=short['dump_B_J']-ref['dump_B_J'],
          command_change_s=cmd-base['attempts'][-1]['command_s'],bank_change_V=short['storage_end_V']-ref['storage_end_V'])
        if method=='gear':
            assert identity and result['comparison']==base['comparison']
            assert result['attempts'][-1]['stop_s']==base['attempts'][-1]['stop_s']
        if result['complete']:
            assert final['reason'] is None and final['end_s']>=1.8-1.e-8
            full=review.recording(result['full'],cmd,1.8,idx,34,'fast','ramp')
            energy_change=full['dump_B_J']-short['dump_B_J']
            assert abs(energy_change-final['history']['later_dump_2_J'])<1.e-5
    sources=[Path(__file__),Path(ramp.__file__),Path(review.__file__),Path(actions.__file__),Path(scr.__file__),orig]
    data=dict(hardware_verified=False,release=False,method=method,step_us=us,fault=review.LABEL[idx],idx=idx,
        comparison=comparison,physical_deck_and_command_equal=identity,attempts=attempts,rejection=problem,
        through_1p8_s=result is not None and result['complete'],rows=result,hashes={p.name:sha(p) for p in sources},
        scope='A second integrator at unchanged component values. Stop conditions can differ. The last point of a failed extension is diagnostic only. No SCR latch, hold, release, safe energy or restart qualification.')
    f=target.with_suffix('.pending')
    f.write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')
    f.replace(target)
    return data


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for item in sys.argv[2:]:
        index,method,step=item.split(':')
        q=run(folder,int(index),float(step.rstrip('P')),method,step.endswith('P'))
        if isinstance(q,str):print(item,q)
        else:print(item,q['through_1p8_s'],q['attempts'][-1]['end_s'],q['comparison'],q['rejection'],flush=True)
