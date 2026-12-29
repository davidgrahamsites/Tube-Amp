"""Check narrower lead budgets for the 5 V doubler without relaxing the load.
Use the earlier independent extremes as controls. Report every failed sensitivity case.
"""
from hashlib import sha256
from pathlib import Path
from itertools import product
import json
import sys
import trench_limits as m

SOURCE=m.E/'trench-mixed.json'


def run(folder):
    ref=json.loads(SOURCE.read_text())
    code=[Path(__file__),Path(m.__file__),Path(m.base.__file__),Path(m.h.__file__),SOURCE]
    assert len(ref['rows'])==768 and ref['hashes'][code[1].name]==m.sha(code[1])
    samples=[]
    for part in (m.SF,m.SB):
        controls=[r for r in ref['rows'] if r['part']==part]
        for key,way in (('winding_A',max),('trough_V',min),('max_half_W',max),('ripple_A',max)):
            old=way(controls,key=lambda a:a[key])
            assert sha256(m.fixture(*old['args'])[0].encode()).hexdigest()==old['deck']
            samples.append((key,old))
    rows=[]
    # Screen a fixed input power near 10 W and the earlier +5 percent power.
    for part,ac,p in product((m.SF,m.SB),(12,15,18),(10.,10.44343125)):
        for name,old in samples:
            if old['part']!=part:continue
            args=old['args'][:8]+[ac,75,p/9.946125]
            trial=m.one(args,10e-6)
            assert abs(trial['input_W']-p)<1e-6
            rows.append(dict(from_extreme=name,baseline=old['deck'],trial=trial))
        print('limits',part,ac,p,min(r['trial']['trough_V'] for r in rows[-4:]),
              max(r['trial']['winding_A'] for r in rows[-4:]),flush=True)
    # Check every cold-drop combination at both ends. Include the max DC drop.
    expanded=[]
    for ac in (12,18):
        for n,over,temp,w,c,r in product((120,220),(False,True),(20,80),(.8,1.2),(.8,1.2),(.003,.045)):
            expanded.append(m.one([n,over,temp,w,c,r,m.SF,'cold',ac,75,1.05]))
        print('expanded',ac,min(x['trough_V'] for x in expanded[-64:]),
              max(x['winding_A'] for x in expanded[-64:]),flush=True)
    fine=[]
    for key,way in (('trough_V',min),('winding_A',max),('max_half_W',max),('ripple_A',max)):
        choice=way(expanded,key=lambda a:a[key])
        fine.append(dict(key=key,baseline=choice['deck'],trial=m.one(choice['args'],4.e-6)))
    assert len(rows)==48 and len(expanded)==128
    doc=dict(release=False,hardware_verified=False,scope='Low lines only. Reuse four separate extreme inputs per package. Check the PSMC cold-drop grid at both limits. Trial series resistance includes the bypass. No release of any parts or specific lead construction.',
             rows=rows,expanded=expanded,refined=fine,hashes={f.name:m.sha(f) for f in code})
    (m.E/'heater-band.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
