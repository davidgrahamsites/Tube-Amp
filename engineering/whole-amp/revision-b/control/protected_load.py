"""Replay rectifier load with another 2 mA allowed for protection and loss."""
from pathlib import Path
from hashlib import sha256
from concurrent.futures import ProcessPoolExecutor
import sys
import json
import auxiliary as aux

OUT=aux.REV/'evidence'
IN=OUT/'auxiliary.json'


def run(folder):
    inputs=list(aux.jobs())[6:]
    rows=json.loads(IN.read_text())['rows'][6:]
    assert len(inputs)==len(rows)==464
    todo=[(i,(t[0],t[1],t[2],.010,t[4]),folder) for i,t in enumerate(inputs)]
    with ProcessPoolExecutor(max_workers=2) as pool:
        data=list(pool.map(aux.task,todo))
    for trial,old in zip(data,rows,strict=True):
        for name in ['line_V','empty','case','tap','path','raw_A']:
            assert trial[name]==old[name]
        assert trial['added_A']==.010
    report=dict(hardware_verified=False,initial_sha256=sha256(IN.read_bytes()).hexdigest(),
        method='Apply an extra 2 mA on top of the +8 mA control trial. Put all 10 mA through U5 to stress both feed resistors. Use the same full 2.20 mA timing allowance. Retain both load signs and two charger states.',
        rows=data)
    (OUT/'supply-10mA.json').write_text(json.dumps(report,indent=1,allow_nan=False)+'\n')
    print('completed',len(data),len({r['digest'] for r in data}),min(r['U4_input_V'] for r in data))


if __name__=='__main__':
    f=Path(sys.argv[1])/'load10'
    f.mkdir(exist_ok=True)
    run(f)
