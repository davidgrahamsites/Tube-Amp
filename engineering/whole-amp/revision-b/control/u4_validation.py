"""Compare LTspice .meas residuals with independent sums on the very same uncompressed time steps."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import re
import json
import subprocess

import u4_trace as trace
from u4_trace import src,E,replay,hashfile,stamp,EXE

JOBS=E/'u4-compare.json'


class Capture(Exception):
    pass


def deck_for(row,original):
    deck=[]
    def capture(source,names,timeout):
        deck.append(source)
        raise Capture
    with TemporaryDirectory() as work,patch.object(src,'measures',capture):
        try:
            replay.repeat(Path(work),original,row['index'],row['actual_pullup'],row['step_us'],row['case']['output_uF'])
        except Capture:
            pass
    text,=deck
    assert stamp(text)==row['new']
    # Avoid saving more than nine public variables. Keep the same residual measurement statements.
    active=replay.live(row['case']['shorted'])
    probes=[s for s in text.splitlines() if not s.lower().startswith('.meas') or 'tran residual' in s]
    assert sum('tran residual' in s for s in probes)==len(active)
    return '\n'.join(probes)+'\n.options numdgt=15\n.save V(cmd1) V(cmd2) V(sin) V(mid) V(eout) V(res) I(V1mon) I(V2mon)\n.end\n'


def trial(folder,case,orig):
    d=deck_for(case,orig)
    checks=[Path(__file__),Path(trace.__file__),Path(replay.__file__),Path(src.__file__),src.MODEL]
    key=stamp(d+''.join(hashfile(s) for s in checks))
    dst=folder/('u4-live-'+key+'.json')
    if dst.exists():
        return json.loads(dst.read_text())
    with TemporaryDirectory(prefix='u4-live-') as folder:
        p=Path(folder)/'actual.cir'
        p.write_text(d)
        result=subprocess.run([EXE,'-b',str(p)],timeout=900,capture_output=True)
        log=p.with_suffix('.log').read_bytes().decode('utf-16le')
        if result.returncode:raise RuntimeError(log[-1400:])
        a=trace.binary(p.with_suffix('.raw').read_bytes())
    stages=[]
    for j in replay.live(case['case']['shorted']):
        name='residual'+str(j)
        line=next(s for s in log.splitlines() if s.startswith(name+':'))
        value=float(re.search(r'=\s*([-+.\deE]+)',line)[1])
        independent=trace.check(a,j,case['case']['limit'])
        stages.append(dict(independent,reported_residual_A=value,
            previous_residual_A=case['observed'][name],delta_A=value-independent['maximum_error_A']))
    t,y=a['time'],a['v(res)']
    report=dict(index=case['index'],case=case['case'],same_physical_input=case['new'],actual_pullup=case['actual_pullup'],
        trace_sha256=stamp(d),samples=len(t),step_us=case['step_us'],stages=stages,
        peak_V=y.max(),late_V=y[t>=.05].min())
    assert abs(report['peak_V']-case['observed']['peak_v'])<.001
    assert abs(report['late_V']-case['observed']['late_v'])<.001
    dst.write_text(json.dumps(report,allow_nan=False))
    print(case['index'],case['case']['output_uF'],len(t),[(r['reported_residual_A'],r['maximum_error_A']) for r in stages],flush=True)
    return report


def main(folder):
    q=json.loads(JOBS.read_text())
    files=[Path(__file__),Path(trace.__file__),Path(src.__file__),Path(replay.__file__),src.MODEL,replay.limits.RAMP,JOBS]
    for f in files:
        if f.name in q['hashes']:assert hashfile(f)==q['hashes'][f.name]
    original=json.loads(replay.limits.RAMP.read_text())['rows']
    allq=q['rows']
    base=[r for r in allq if not r['actual_pullup'] and r['step_us']==.5]
    assert [r['index'] for r in base]==[50,51]
    for mode in ('both good','first','second'):
        for large in (False,True):
            group=[r for r in allq if r['actual_pullup'] and (r['case']['output_uF']==160)==large and r['case']['shorted']==mode]
            if group:base.append(max(group,key=lambda x:x['max_law_error_A']))
    rows=[trial(folder,r,original[r['index']]) for r in base]
    output=dict(hardware_verified=False,release=False,scope='Matched 64-bit samples and residual probes. Worst printed residual in each available combination of series switch state and capacitance group. Retain the two forced high cases. This tests a numerical expression only.',
        hashes={f.name:hashfile(f) for f in files},rows=rows)
    (E/'u4-validation.json').write_text(json.dumps(output,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':main(Path(sys.argv[1]))
