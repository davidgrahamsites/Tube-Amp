"""Verify an actual diode across the screen choke on empty-bank and welded-contact faults."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
import json
from pathlib import Path

from check_ht_precharge import AMP,simulate

SHA='6e55d5d9ce2abbeed15dd4e3835e309470c10d57ff1fd10e8efad7b5150b63c8'


def check(job):
    model,mains,bank,film,state,mode=job
    case=(mains,90,680.,3.,state)
    run=dict(end=3.5 if state=='timed' else .8,bank_factor=bank,film_factor=film)
    guard=None if mode=='open_guard' else model
    baseline=simulate(case,**run,guard_model=guard)
    # The primary contact opens after the latest allowed fast trip, at most
    # one complete mains period after the first pulse for these welded cases.
    # Verify the first cycle exceeds the late threshold in an independent run.
    result=dict(bank_scale=bank,film_scale=film,guard=mode,uninterrupted=baseline)
    if state=='closed' and mode=='fitted':
        assert baseline['first_cycle_Arms']>.450*1.05
        at=1/(60 if mains==120 else 50)+.020
        result['contact_command_s']=at
        result['opened']=simulate(case,**run,guard_model=model,cut_s=at)
    return result


def read_model(path):
    data=Path(path).read_bytes()
    assert sha256(data).hexdigest()==SHA
    return '.MODEL DI_US1M'+data.decode().split('.MODEL DI_US1M',1)[1]


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('model')
    args=parser.parse_args()
    model=read_model(args.model)
    jobs=[(model,m,b,f,state,mode) for m in (120,220) for b in (.8,1.2) for f in (.9,1.1)
          for state,mode in [('closed','open_guard'),('closed','fitted'),('timed','fitted')]]
    with ProcessPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(check,jobs))
    (AMP/'simulation/screen-start-clamp.json').write_text(json.dumps(dict(checkpoint='CB-261',
        diode='US1M',model_sha256=SHA,film='Panasonic EZPV60506MTC 50 uF, 600 V, ±10%',rows=rows,
        hardware_verified=False),indent=1)+'\n')
