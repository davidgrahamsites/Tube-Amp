"""Replay the conditional duplex pickup and control checks."""
import argparse
from hashlib import sha256
import json
import limits
import dual

def calculate():
    d=limits.analyze()
    f=dual.exercise()
    assert len(d['trials'])==36 and sum(c['corners'] for c in d['corners'])==24576
    assert f['single']==234 and f['one_side_override']==90
    pins=[limits.RECORD,*[limits.ROOT/name for name in ('limits.py','dual.py','check.py')]]
    return dict(task='FB-501',hardware=False,logic=f,limits=d,
                files={str(p.relative_to(limits.ROOT.parent)):sha256(p.read_bytes()).hexdigest() for p in pins})

def main():
    parser=argparse.ArgumentParser()
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--save',action='store_true')
    action.add_argument('--check',action='store_true')
    args=parser.parse_args()
    path=limits.ROOT/'evidence'/'duplex.json'
    r=calculate()
    doc=json.dumps(r,indent=2,allow_nan=False)+'\n'
    if args.save:path.write_text(doc)
    else:assert doc==path.read_text()
    print('24576 corners plus 8192 control alternatives, 36 ramp checks, 234 single faults, 117 common controls')
    print('4.75 V margin, 4.90 V conditional margin:',r['limits']['start_4p75_margin_V'],r['limits']['optional_4p9_margin_V'])
    for b in (10.,1.,.01):
        rows=[v for v in r['limits']['trials'] if v['GBW_MHz']==b]
        print(b,'MHz before',sum(x['precedes'] for x in rows),'within 90',sum(x['within_90us'] for x in rows))

if __name__=='__main__':main()
