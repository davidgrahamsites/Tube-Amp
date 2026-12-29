"""Summarize direct closures and the finite-conductance recovery checks."""
import json
from pathlib import Path
import sys
import models as m
import startup


def collect(folder):
    read=lambda name:json.loads((folder/name).read_text())
    cases=list(startup.cases())
    rows=[]
    for i,case in enumerate(cases):
        prefix='finite' if i in (12,13) else 'start'
        row=read(f'{prefix}-{i:02}.json')
        assert row['case']==json.loads(json.dumps(case))
        if i in (12,13):
            row['ideal_switch_status']='Solver stopped at the reference switch. This result uses a 10 us conductance change.'
        rows.append(row)
    assert len({r['revision'] for r in rows if 'revision' in r})==1
    assert rows[0]['first_40V_s']<.000020
    assert all(r['limits_met'] and r['charge_screen'] for r in rows[1:])
    alternative=[read(f'finite-{i}.json') for i in (112,113)]
    change=max(abs(row['regulator']['peak_abs_V']-r['regulator']['peak_abs_V'])
               for row,r in zip(alternative,rows[12:14]))
    assert change < .02
    for r in rows+alternative:
        r['voltage_screen_only']=r.pop('limits_met')
        r['regulator_current_screen']=r['regulator']['peak_abs_A']<=.100
    inputs=[Path(__file__).with_name(name+'.py') for name in ('models','startup','finite')]
    record=dict(method='CB-481 and CB-482 startup. C29 and C30 in parallel. Two protective shunts across the reference pins. Extra US1M and two independent sets of residual loads. Abrupt cutoff closure is a stress control, not a hardware proposal.',
                limitations='Voltage screen tests only regulator and gate limits. The original unprotected control stops counting at the first violating sample. Do not assign a device value beyond the rating. Timed reference release is a sensitivity. The first 120 ms of a 12 s delay models an absent reference.',
                sources={p.name:m.sha256(p.read_bytes()).hexdigest() for p in inputs},
                hardware_verified=False,rows=rows,refined=alternative,
                alternative_peak_change_V=change,shaped_reference_indices=[12,13],
                source_overcurrent_cases=sum(not r['regulator_current_screen'] for r in rows[1:]))
    (m.OUT/'startup.json').write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')
    print(rows[0]['first_40V_s'],max(r['regulator']['peak_abs_V'] for r in rows[1:]),change,record['source_overcurrent_cases'])


if __name__=='__main__':
    collect(Path(sys.argv[1]))
