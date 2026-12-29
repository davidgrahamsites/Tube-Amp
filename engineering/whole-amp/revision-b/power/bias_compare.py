"""Cross-check quiet bias events with the complete effects path. Preserve each contact law."""
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
from hashlib import sha256
import sys
import json

import bias_records as check
from bias_records import bias,op,latency

IDEAL=(0,1,3,4,5,6,8,14,15)
FINITE=(2,7,9,10,11,12,13,0,8)
BASE=bias.m.OUT/'bias-quiet.json'


def event(folder,i,smooth):
    case=list(bias.cases())[i]
    d=bias.protected((folder/f"basis-{case['line']}.cir").read_text(),case['uF'])
    if not smooth:
        src=bias.one((i,case,folder))
    elif i in (10,12):
        src=latency.replay(folder,i,True)
    else:
        src=op.analyze(folder,i,True)
    assert all(src['case'][k]==v for k,v in case.items())
    return check.confirm(i,d,src,smooth)


def metrics(row):
    c=row['observed']
    def mx(key):return max(t[key]['mean100_max_after'] for t in c['tubes'].values())
    return dict(grid_V=c['prior_grid_V'],open_grid_V=c['grid_at_open_V'],command_ms=max(row['trip']['commands_s'].values())*1000,
                plate_W=mx('plate_W'),screen_W=mx('screen_feed_W'),main_V=c['end_V']['b_main'])


def run(folder,probe=False):
    q=json.loads(BASE.read_text())
    for f,digest in q['hashes'].items():assert digest==check.hashes()[f]
    rows=[]
    missing=[]
    for law,indices in [(False,IDEAL),(True,FINITE)]:
        for i in indices:
            print('check',i,law,flush=True)
            with ExitStack() as stack:
                if probe:
                    stack.enter_context(patch.object(bias,'simulate',side_effect=FileNotFoundError))
                try:
                    row=event(folder,i,law)
                except FileNotFoundError:
                    if not probe:raise
                    missing.append((i,law))
                    continue
            old=q['nominal'][i]
            assert old['index']==i and old['observed']['stop_s']==row['observed']['stop_s']
            for k in ('line','fault','step','uF'):assert old['case'][k]==row['case'][k]
            ref=metrics(old)
            row['full_minus_quiet']={k:v-ref[k] for k,v in metrics(row).items()}
            rows.append(row)
    report=dict(hardware_verified=False,release=False,rows=rows,missing=missing,
       hashes={**check.hashes(),**{f.name:sha256(f.read_bytes()).hexdigest() for f in [Path(__file__),Path(check.__file__),BASE]}},
       scope='Full idle effects model versus quiet return. Finite opening uses matched contact motion. Ideal comparisons also change contact law. Separate no-reserve case 13. Neither comparison validates driven overload or real relay timing.')
    if probe:
        dest=folder/'compare-available.json'
    else:
        assert not missing and len(rows)==18 and set(r['index'] for r in rows)==set(range(16))
        dest=bias.m.OUT/'bias-compare.json'
    dest.write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    print('confirmed',len(rows),'remaining',missing,flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),'--preview' in sys.argv[2:])
