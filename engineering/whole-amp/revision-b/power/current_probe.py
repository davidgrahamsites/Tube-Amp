"""Isolate simulator current monitors without changing their controlled-source equations."""
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
import json
import sys
import numpy as np
import pin_tail as tail
from pin_tail import actions,ramp,scr,read,sha,E,review

RECT=(('Brect cb506_rect 0 V=I(Vcharge)','Hrect cb506_rect 0 Vcharge 1'),)
REFERENCE=(('B_K K A I=-I(E_K)','F_K K A E_K -1'),('B_R R A I=-I(E_R)','F_R R A E_R -1'))
METERS=(('Bcutobs cutoff_ma 0 V=1000*I(Vcuti)','Hcutobs cutoff_ma 0 Vcuti 1000'),
        ('Bguard cb506_guard 0 V=I(Vcatch)','Hguard cb506_guard 0 Vcatch 1'),
        ('Bstage cb506_stage 0 V=I(Vmeasure)','Hstage cb506_stage 0 Vmeasure 1'))
VARIANTS={'meter':RECT,'ref':REFERENCE,'linear':RECT+METERS+REFERENCE}
EXTRA=('xpre.g','xpre.g2','xpre.s','xpre.mid','xpre.gref','xpre.gref2','xpre.adj','b_early','cb506_rect')


def substitute(original,kind):
    result=original
    for a,b in VARIANTS[kind]:
        assert result.splitlines().count(a)==1 and b not in result,a
        result=result.replace(a,b)
    assert restore(result,kind)==original
    return result


def restore(deck,kind):
    for a,b in VARIANTS[kind]:
        assert deck.count(b)==1
        deck=deck.replace(b,a)
    return deck


def path(index,kind,us):
    return E/f'pin-probe-{index}-{kind}-{us:g}.json'


def run(folder,index,kind,us,preview=False):
    prior=E/review.name('ramp',index,34,'fast',us)
    original=read(prior)
    source=original['attempts'][0]['fixture']
    target=path(index,kind,us)
    files=[prior,Path(__file__),Path(tail.__file__),Path(review.__file__),Path(actions.__file__),
           Path(scr.__file__),Path(ramp.__file__)]
    meta=dict(hardware_verified=False,release=False,idx=index,step_us=us,kind=kind,reference=source,
        hashes={f.name:sha(f) for f in files},
        scope='Replace selected current-driven expressions by ideal current-controlled sources of the same sign and gain. Identical setup and command. A solver diagnostic only. No change to actual hardware.')
    if target.exists() and not preview:
        old=read(target)
        assert all(old[k]==v for k,v in meta.items())
        return old
    traces=[]
    def circuit(*args):
        raw=tail.CIRCUIT(*args)
        assert source==actions.bias.fixture_hash(raw)
        return substitute(raw,kind)
    def record(deck,step,nodes):
        assert actions.bias.fixture_hash(restore(deck,kind))==source
        actions.bias.hold.SP.logs.clear()
        t,w,reason=tail.TRACE(deck,step,tuple(dict.fromkeys(nodes+EXTRA)))
        cmd=original['attempts'][0]['command_s']
        details=dict(samples=len(t),stop_s=float(t[-1]),reason=reason,fixture=actions.bias.fixture_hash(deck))
        if t[-1]>cmd+.18:
            details['history']=tail.metrics(t,w,cmd)
            details['rect_end_A']=float(w['cb506_rect'][-1])
        traces.append(details)
        return t,w,reason
    with TemporaryDirectory(dir=folder) as name,patch.object(actions,'E',Path(name)), \
        patch.object(actions,'circuit',circuit),patch.object(actions,'trace',record), \
        patch.object(scr,'build',ramp.finite),patch.object(scr,'dissipation',ramp.measure):
        key=actions.run(folder,index,34,'fast',us,True)
        if preview:return key
        print('current_probe.py',index,kind,us,key,flush=True)
        try:
            result=actions.run(folder,index,34,'fast',us)
            problem=None
        except (AssertionError,ValueError):
            import traceback
            problem=traceback.format_exc()[-950:]
            result=None
    assert len(traces)==1 and traces[0]['fixture']==key
    data=dict(**meta,trace=traces[0],result=result,problem=problem)
    if result:
        data['metrics']=assess(data,original)
    tmp=target.with_suffix('.pending')
    tmp.write_text(json.dumps(data,allow_nan=False,indent=1)+'\n')
    tmp.replace(target)
    return data


def assess(data,original):
    result=data['result']
    idx,step=data['idx'],data['step_us']
    command=original['attempts'][-1]['command_s']
    assert result['attempts'][-1]['command_s']==command
    assert result['attempts'][-1]['fixture']==data['trace']['fixture']
    assert result['attempts'][-1]['stop_s']==data['trace']['stop_s']
    assert result['complete']==(data['trace']['reason'] is None)
    def metrics(result,section):
        return review.recording(result[section],command,command+.18 if section=='comparison' else 1.8,idx,34,'fast','ramp')
    baseline=metrics(original,'comparison')
    repeat=metrics(result,'comparison')
    delta={k:repeat[k]-baseline[k] for k in ('plate_W','peak_W','storage_end_V','dump_B_J','pass_J')}
    return dict(short=repeat,delta=delta,through_1p8_s=metrics(result,'full') if result['complete'] else None)


if __name__=='__main__':
    folder=Path(sys.argv[1])
    for spec in sys.argv[2:]:
        idx,name,step=spec.rstrip('P').split(':')
        q=run(folder,int(idx),name,float(step),spec.endswith('P'))
        if isinstance(q,str):print(spec,q)
        else:print(spec,q['trace']['stop_s'],q['trace']['reason'],q['problem'],flush=True)
