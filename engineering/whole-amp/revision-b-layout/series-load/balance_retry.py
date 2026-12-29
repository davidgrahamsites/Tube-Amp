"""Repeat an over-limit rectifier balance at tighter integration tolerances. Keep the rejected trial."""
from hashlib import sha256
from unittest.mock import patch
import json,math,os
from installed_regulators import measure,r

NORMAL='reltol=1e-7 abstol=1e-11 vntol=1e-8'
FINE='reltol=1e-8 abstol=1e-12 vntol=1e-9'
TIGHT='reltol=1e-9 abstol=1e-13 vntol=1e-10'
LIMIT=1.e-5


def rejected(exc):
    tb=exc.__traceback__
    while tb.tb_next:tb=tb.tb_next
    frame=tb.tb_frame
    if frame.f_code.co_name!='evaluate' or frame.f_globals.get('__name__')!='screen_envelope':raise exc
    err=frame.f_locals.get('kcl')
    if len(exc.args)!=1 or err!=exc.args[0] or not math.isfinite(err) or err<LIMIT:raise exc
    return float(err)


def point(supply,index,step,verify):
    assert step==39
    home=supply.folder
    work=home/'series-precise'
    key=f'{index}-{step}-{supply.signature[:20]}'
    record=work/(key+'-origin.json')
    if not record.exists():
        try:return measure(supply,index,step,verify),None
        except AssertionError as exc:
            if verify:raise
            err=rejected(exc)
        print('balance_retry.py',index,err,'A rejected. Tighten solver.',flush=True)
        work.mkdir(exist_ok=True)
        part=record.with_suffix('.tmp')
        part.write_text(json.dumps(dict(index=index,normal_A=err,
            signature=supply.signature,limit_A=LIMIT),allow_nan=False)+'\n')
        part.replace(record)
    origin=json.loads(record.read_bytes())
    assert origin['index']==index and origin['signature']==supply.signature
    assert origin['normal_A']>=origin['limit_A']==LIMIT
    original=r.SP.load
    def load(deck):
        assert sum(deck.count(k)for k in (NORMAL,FINE,TIGHT))==1
        return original(deck.replace(NORMAL,FINE).replace(FINE,TIGHT))
    with patch.object(supply,'folder',work),patch.object(r.SP,'load',load):
        q=measure(supply,index,step,verify)
    assert q['KCL_A']<LIMIT
    evidence=dict(origin,revised_A=q['KCL_A'],deck=q['digest'],settings=TIGHT)
    print('balance_retry.py',index,q['KCL_A'],'A accepted at',TIGHT,flush=True)
    return q,evidence
