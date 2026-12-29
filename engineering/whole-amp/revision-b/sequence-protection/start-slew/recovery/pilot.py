"""Retain all three diagnostic variants. Record any solver stop."""
from adapter import trial,HERE,route
from hashlib import sha256
import json
import sys

def one(tag):
    rows=[]
    for i in (60,61,62):
        for dt in (1.,.25):
            r=trial(i,dt,tag)
            rows.append(dict(index=i,step_us=dt,approach=tag,hash=sha256(route(i,tag).encode()).hexdigest(),**r))
            print(tag,i,dt,r.get('input_A'),r.get('diagnostic',''),flush=True)
    out=HERE/'evidence'/f'{tag}.json'
    out.write_text(json.dumps(rows,allow_nan=False,indent=1)+'\n')

if __name__=='__main__':
    for tag in sys.argv[1:]:one(tag)
