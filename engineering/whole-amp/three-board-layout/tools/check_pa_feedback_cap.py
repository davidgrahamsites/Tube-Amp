"""Check the PA feedback capacitor's leakage, ESR and capacitance at the hot loaded return."""
import argparse
from hashlib import sha256
from itertools import product
import json
from math import log10, pi
from multiprocessing import get_context
from pathlib import Path

from check_pedal_headroom import MODULE, MODEL_SHA, DIODE_SHA, measure


def check_case(job):
    models, rail, hz, name, properties = job
    row = measure((*models, hz, 1.35, rail), feedback_cap=properties)
    if row['complete']:
        gain_error = 20*log10(row['dry']['fundamental_Vpk']/135)
        row.update(error_dB=gain_error, passes_level_and_THD=abs(gain_error)<=.5 and row['dry']['thd_pct']<1)
    return dict(condition=name, **row)


def run(sic, diode):
    assert sha256(Path(sic).read_bytes()).hexdigest()==MODEL_SHA
    assert sha256(Path(diode).read_bytes()).hexdigest()==DIODE_SHA
    # ED-A maximum at rated voltage and reference temperature; neither leakage law is a vendor model.
    rated_uA = .06*47*400+10
    esr120 = .24/(2*pi*120*47e-6)
    options = {'ideal 47u':(47,0,0,'none'),
               'ED proportional leakage':(47,esr120,rated_uA,'resistance'),
               'ED rated current sensitivity':(47,esr120,rated_uA,'current'),
               'ED ESR only':(47,esr120,0,'none'),
               '5uA current sensitivity':(47,esr120,5,'current'),
               '50uA current sensitivity':(47,esr120,50,'current'),
               'film 22u trial':(22,.1,1,'current'),
               'film 22u minus 10 percent':(19.8,.1,1,'current'),
               'film 10u trial':(10,.1,1,'current')}
    jobs = [((sic,diode),rail,hz,name,properties) for (name,properties),rail,hz
            in product(options.items(),(300,320),(20,1000,20000))]
    with get_context('spawn').Pool(4) as pool:
        rows = pool.map(check_case,jobs,1)
    assert all(r['complete'] for r in rows)
    passes = {name: sum(r['passes_level_and_THD'] for r in rows if r['condition'] == name)
              for name in options}
    assert passes['ideal 47u'] == passes['film 22u trial'] == passes['film 22u minus 10 percent'] == 6
    assert passes['ED rated current sensitivity'] == 0
    assert [r['hz'] for r in rows if r['condition'] == 'film 10u trial' and not r['passes_level_and_THD']] == [20, 20]
    return dict(checkpoint='CB-153',candidate='EEUED2G470',rated_limit_uA=rated_uA,
                ESR_from_max_loss_tangent_at_120Hz_ohm=esr120,receiver_model_sha256=MODEL_SHA,
                diode_model_sha256=DIODE_SHA,temperature_C=85,rows=rows,
                limits='Stiff rails and nominal surrounding parts. Capacitor properties are explicit sensitivities. '
                       'The manufacturer leakage and loss measurements do not establish hot leakage or ESR over frequency. '
                       'The 1 uA film and 0.1 ohm ESR are design trials. No prototype or power-down test.')


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('sic');parser.add_argument('diode');args=parser.parse_args()
    (MODULE/'review/pa-feedback-cap.json').write_text(json.dumps(run(args.sic,args.diode),indent=2)+'\n')
