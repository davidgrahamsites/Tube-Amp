"""Test the screen guard with finite contact motion instead of an ideal discontinuity."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from unittest.mock import patch
import guard_pulse as pulse
import opening

m=pulse.m
BASE=m.reference_loads


def with_contact(raw,duration_us):
    d=BASE(raw)
    s='Sbreaker line after_cut allow 0 cut_model'
    assert d.count(s)==1
    card=opening.CONTACT.replace('Bprimary','Bbreaker').replace('contact','after_cut').replace('permit','allow')
    d=d.replace(s,card)
    v=next(l for l in d.splitlines() if l.startswith('Vcut allow '))
    start=float(v.split()[-4])
    stop=start+duration_us*1e-6
    assert abs(start-.04)<1e-9 or abs(start-(1/60+.020))<1e-9
    return m.replace_card(d,'Vcut',f'Vcut allow 0 PWL(0 1 {start} 1 {stop} 0)')


def run(folder):
    path=m.OUT/'weld.json'
    controls=m.OUT/'guard-pulse.json'
    assert json.loads(controls.read_text())['hashes']['weld.json']==sha256(path.read_bytes()).hexdigest()
    tests=[r['case'] for r in json.loads(path.read_text())['rows'] if r['case']['interrupt']]
    records=[]
    for us in (10.,1.,100.):
        with patch.object(m,'reference_loads',lambda src:with_contact(src,us)):
            for c in tests:
                for dt in (5e-6,1.25e-6):
                    row=pulse.refine(folder,c,dt)
                    records.append(dict(duration_us=us,**row))
                    print('finite',len(records),us,c['source_V'],c['paths'],dt,row['native']['abs_peak_A'],flush=True)
        (folder/'guard-motion.json').write_text(json.dumps(records,allow_nan=False))
    assert len(records)==36
    doc=dict(hardware_verified=False,release=False,
        method='Reuse the verified smooth log-conductance transition. Start after one cycle plus 20 ms. Keep the diode models and both capacitor branches. No contact bounce, arc, lead inductance or magnetic saturation.',
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(opening.__file__),
            Path(pulse.__file__),path,controls)},events=records)
    (m.OUT/'guard-motion.json').write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
