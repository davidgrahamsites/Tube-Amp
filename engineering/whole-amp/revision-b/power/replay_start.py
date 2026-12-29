"""Reproduce the interrupted reference trials without reusing a stale circuit.

A working directory may already contain the raw results from startup.py and finite.py.
Validate every circuit digest against an independent rebuild before accepting it.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
import startup
import finite
import models as m


class Captured(Exception):
    pass


def signature(desc,model,rise):
    original=startup.modify
    def capture(text,job):
        net=original(text,job)
        if rise:net=finite.finite(net,rise)
        raise Captured(sha256(net.encode()).hexdigest())
    with patch.object(startup,'modify',capture):
        try:startup.run(desc,model)
        except Captured as c:return c.args[0]
    raise AssertionError('No circuit')


def run(folder,model):
    folder.mkdir(exist_ok=True,parents=True)
    inputs=[Path(startup.__file__),Path(m.__file__),Path(m.bank.__file__),Path(m.legacy.__file__),
            m.legacy.HD/'sources/ATL431A_TRANS.LIB',m.bank.REFERENCE,model]
    digest=lambda fs:{p.name:sha256(p.read_bytes()).hexdigest() for p in fs}
    revision=sha256(json.dumps(digest(inputs)).encode()).hexdigest()
    def trial(i,job,rise=None):
        key='finite' if rise else 'start'
        cache=folder/f'{key}-{i:02}.json'
        expected=signature(job,model,rise)
        rec=json.loads(cache.read_text()) if cache.exists() else {}
        if rec.get('net_sha256')!=expected or rec.get('case')!=json.loads(json.dumps(job)) or (
                rec.get('reference_conductance_rise_s')!=rise if rise else rec.get('revision')!=revision):
            if rise:rec=finite.test((i,job,rise),folder,model)
            else:
                rec=startup.run(job,model)
                rec['revision']=revision
                cache.write_text(json.dumps(rec,allow_nan=False)+'\n')
        assert rec['net_sha256']==expected and rec['charge_screen']
        rec['voltage_screen_only']=rec.pop('limits_met')
        rec['regulator_current_screen']=rec['regulator']['peak_abs_A']<=.1
        return rec
    desc=list(startup.cases())
    altered=[12,13]
    rows=[trial(i,d,10e-6 if i in altered else None) for i,d in enumerate(desc)]
    fine=[trial(i+100,dict(desc[i],step=25e-6),s) for i,s in zip(altered,(1e-6,25e-6),strict=True)]
    assert rows[0]['first_40V_s']<20e-6 and not rows[0]['voltage_screen_only']
    assert all(r['voltage_screen_only'] for r in rows[1:])
    high=sum(r['source_over_100mA_s']>0 for r in rows[1:])
    assert high==27 and all(not r['regulator_current_screen'] for r in rows)
    result=dict(method='CB-481 and CB-482 startup. C29 and C30 in parallel. Two backup shunts. Two guard diodes and paired monitor loads except the unprotected control. Use abrupt closure as the stress control.',
      limitations='Report first overvoltage and separate source current. Delay the references on purpose. A 12 s delay keeps the affected reference absent throughout the 120 ms observation.',
      sources=digest(inputs+[Path(finite.__file__),Path(__file__)]),hardware_verified=False,
      rows=rows,refined=fine,alternative_peak_change_V=max(abs(rows[i]['regulator']['peak_abs_V']-r['regulator']['peak_abs_V'])
          for i,r in zip(altered,fine,strict=True)),shaped_reference_indices=altered,source_overcurrent_cases=high)
    print('verified inputs',len(rows),len(fine),'source over 100 mA',high,
          'control first violation',rows[0]['first_40V_s'],flush=True)
    (m.OUT/'startup.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1])/'start',Path(sys.argv[1])/'us1m')
