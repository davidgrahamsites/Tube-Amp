"""Repeat the higher-load runs. Change only the stressed ESR ceiling and retain the load and loss bounds."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import json
from hashlib import sha256

import bank_options as trial
import feeds
from auxiliary import REV


def check(z):
    folder,i=z
    prior=trial.DATA[i]
    result=trial.run_case(prior,folder,esr=.120)
    row=result['row']
    for key in ('empty','line_V','raw_A','case','path','tap','added_A'):
        assert row[key]==prior[key],(key,row[key],prior[key])
    before=result['load']['before']
    after=result['load']['after']
    warm=before[3]==.012
    assert warm or before[3]==.18
    assert after[:3]==before[:3] and after[4]==before[4]
    assert after[3]==(.012 if warm else .12)
    if warm:
        assert abs(row['pos_V'][0]-prior['pos_V'][0])<1e-5
    print('verified',i,row['line_V'],after[3],row['pos_V'][0],flush=True)
    return dict(i=i,old=prior['digest'],esr=after[3],row=row)


def run(folder):
    assert len(trial.DATA)==464
    with ProcessPoolExecutor(2) as pool:
        records=list(pool.map(check,[(folder,i) for i in range(464)]))
    reduced=feeds.sweep([x['row'] for x in records])
    option=reduced['snapshots'][15]
    assert option['pair']=='3.00 screened' and option['U5']=='8.2 screened'
    out=dict(hardware_verified=False,source=sha256(trial.SRC.read_bytes()).hexdigest(),
        method='Repeat the +10 mA cases. Set the high ESR endpoint to 120 milliohms. Keep the 12 milliohm endpoint and all load, leakage, wire, air and thermal assumptions. Recompute the 3.00 and 8.2 ohm screened pair calculations. No measured bank data.',
        cases=records,selection=option,applied=reduced['selected'])
    (REV/'evidence/bank-screen.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print('Done',len(records),min(r['row']['pos_V'][0] for r in records),option)


if __name__=='__main__':run(Path(sys.argv[1]))
