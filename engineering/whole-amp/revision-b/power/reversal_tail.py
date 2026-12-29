"""Check the reverse-diode current tail with C28 short and the reserve removed."""
import json
from pathlib import Path
from hashlib import sha256
import sys
import fall_pulse as pulse


def run(folder):
    cases=[(35.,.001,6.),(30.,.001,3.),(20.,.001,3.),(35.,.0008,3.),(15.,.001,3.)]
    results=[]
    for step,rel,end in cases:
        rec=pulse.execute(folder,0.,step,2,rel,end,True)
        results.append(rec)
    doc=dict(hardware_verified=False,release=False,records=results,scope='Follow zero-reserve current beyond 1.8 s. Same command and C28 fault as falling_rails. No time-to-touch conclusion.',
        sources={p.name:sha256(p.read_bytes()).hexdigest() for p in [Path(__file__),Path(pulse.__file__),Path(pulse.f.__file__),folder/'us1m']})
    (pulse.m.OUT/'reversal-tail.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
