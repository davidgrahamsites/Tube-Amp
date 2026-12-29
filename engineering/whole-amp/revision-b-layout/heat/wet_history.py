"""Test whether changing only the sequence of prior decks changes the 3.75 V solution."""
from hashlib import sha256
from unittest.mock import patch
from platform import machine
from pathlib import Path
import sys
import json
import numpy as np
import wet_cell as w
from wet_tone import seed,SP,E,read,sha,fixture

SERIES={
 'fresh':(3.75,3.75),
 'neighbor':(2.5,3.75,3.75),
 'original':(0.,.005,1.25,2.5,3.75,3.75),
 'last':(4.995,3.75,3.75)}


def sample(q):
    # Capture the actual deck and solver commands. Compare both excitations.
    fixed=fixture(q)
    copy,request=SP.load,SP.cmd
    files=[]
    instructions=[]
    op=[]
    def load(deck):
        if not files:assert deck==fixed
        files.append(sha256(deck.encode()).hexdigest())
        instructions.append([])
        return copy(deck)
    def log(cmd):
        value=request(cmd)
        if not files:return value
        instructions[-1].append(cmd)
        if cmd=='op':
            nodes={k:float(SP.vector('v('+k+')')[-1]) for k in w.NODES}
            nodes['control_A']=float(SP.vector('i(v.xota.v3)')[-1])
            op.append(nodes)
        return value
    seed.calibrated.cache_clear()
    with patch.object(SP,'load',load),patch.object(SP,'cmd',log):
        results,direct=seed.calibrated(q['trim_total_ohm'],q['command_V'])
    assert len(op)==len(files)==len(instructions)==2
    assert abs(direct['out']-op[-1]['out'])<1.e-8
    gain=abs(results[seed.cal.IDX,1,0])
    return dict(dc=q['command_V'],decks=files,settings=instructions,bias=op,original=q['gain'],
        gain=float(gain),difference=float(gain-q['gain']))


def run(folder,key):
    seed.cal.base.FREQ=seed.cal.FREQ
    saved=E/'loss-wet.json'
    cases={q['command_V']:q for q in read(saved)['rows']}
    deps=[Path(__file__),Path(w.__file__),saved,Path(seed.__file__),Path(seed.cal.__file__),
          Path(seed.cal.base.__file__),Path(__file__).with_name('wet_tone.py')]
    rows=[]
    for v in SERIES[key]:
        r=sample(cases[v])
        rows.append(r)
        print('wet_history.py',machine(),key,v,r['gain'],r['difference'],r['decks'][0][:9],flush=True)
    assert rows[-1]['decks']==rows[-2]['decks'] and rows[-1]['settings']==rows[-2]['settings']
    result=dict(sequence=key,records=rows,inputs={p.name:sha(p)for p in deps},arch=machine(),
               hardware_verified=False,release=False)
    dest=folder/f'wet-history-{machine()}-{key}.json'
    if '--check'in sys.argv:assert read(dest)==result
    else:dest.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]),sys.argv[2])
