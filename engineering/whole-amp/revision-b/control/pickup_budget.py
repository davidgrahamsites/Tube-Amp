"""Charge two separate 10 mA allowances. Keep the restart pickup converter on the positive raw bank."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import sys
import json
import bank_options as trial
import feeds
from auxiliary import REV,feed
E=REV/'evidence'
RAW_A=.010
LOGIC_A=.010
BASE=feed.revised


def converter(*args,**kw):
    kw['raw_positive_A']+=RAW_A
    return BASE(*args,**kw)


def run(folder,esr):
    prior=json.loads((E/'bank-screen.json').read_text())
    refs=[Path(__file__),Path(feed.__file__),Path(trial.__file__),Path(feeds.__file__),
          Path(trial.a.__file__),Path(trial.a.bridge.__file__),E/'bank-screen.json',trial.SRC]
    sources={p.name:sha256(p.read_bytes()).hexdigest() for p in refs}
    key=sha256(json.dumps(sources,sort_keys=True).encode()).hexdigest()
    cache=folder/('budget-'+key[:16])
    cache.mkdir(exist_ok=True)
    old=prior['cases']
    assert len(old)==len(trial.DATA)==464
    order=sorted(range(len(old)),key=lambda i:old[i]['row']['pos_V'][0])
    records={}
    with patch.object(feed,'revised',converter):
        for ix,i in enumerate(order):
            row=trial.DATA[i]
            ctrl=old[i]
            assert ctrl['old']==row['digest'] and i==ctrl['i'] and row['added_A']==LOGIC_A
            z=trial.run_case(row,cache,esr=esr,inc=LOGIC_A)
            extra=z['row']
            assert row['digest']!=extra['digest'] and ctrl['row']['digest']!=extra['digest']
            assert extra['raw_A']==row['raw_A'] and extra['KCL_A']<1.e-5
            assert z['load']['after'][3]==(.012 if ctrl['esr']==.012 else esr)
            # raw_A in the reusable solver is the original allocation, before this converter.
            rec=dict(extra,prior_raw_A=extra['raw_A'],pickup_raw_A=RAW_A,raw_A=extra['raw_A']+RAW_A,
                     index=i,prior_deck=ctrl['row']['digest'],esr=z['load']['after'][3])
            records[i]=rec
            if ix%32==0 or ix==len(order)-1:
                print('combined',ix+1,min(r['pos_V'][0] for r in records.values()),
                      max(r['rms_A'] for r in records.values()),sum(not r['checks']['positive_voltage'] for r in records.values()),flush=True)
    rows=[records[i] for i in range(464)]
    changes=feeds.sweep(rows)
    selection=changes['snapshots'][15]
    assert selection['pair']=='3.00 screened' and selection['U5']=='8.2 screened'
    out=dict(hardware_verified=False,release=False,
        method='Independent additions to baseline. Allow 10 mA through U5 and an additional 10 mA from the raw positive rail. Hold prior clock, gate and other loads. Test the same bank and screened feed pairs. Keep the regulator heat comparison conditional on voltage regulation.',
        stress_esr_ohm=esr,columns={'raw_A':'Added unregulated positive loads excluding the gate source already in the reference. Sum of prior_raw_A and pickup_raw_A.'},
        rows=rows,regulated=changes['selected'],selection=selection,hashes=sources)
    (E/f'pickup-budget-{round(esr*1000)}.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),float(sys.argv[2]))
