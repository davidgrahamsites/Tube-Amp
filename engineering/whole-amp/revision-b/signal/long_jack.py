"""Characterize a long settle before unmuting. Both receiver switches start conducting."""
from hashlib import sha256
import json
import sys
from pathlib import Path
import jack_release as model

# Positive and negative DC cable offsets and a no-offset control. Full release AT BOTH receivers.
GRID=[(10,100,1,5),(10,300,1,5),(-10,300,1,5),(10,600,1,5),(-10,600,1,5),(0,600,1,5),
      (10,600,5,5),(-10,600,5,5),(10,600,1,1)]


def run(folder,indices):
    base,leg,ref=model.rm.make(model.rm.original(folder))
    hashes={f.name:sha256(f.read_bytes()).hexdigest() for f in [Path(__file__),Path(model.__file__),
                                                              Path(model.jack.__file__),model.E/'jack.json']}
    rows=[]
    for i,(offset,delay,ramp,step) in enumerate(GRID):
        if indices and i not in indices:continue
        args=offset,delay*1000,ramp*1000,True,step
        deck=model.change(base,*args[:-1])
        key=sha256((model.rm.fixture_hash(deck)+str(args)+str(hashes)).encode()).hexdigest()
        cache=folder/f'long-j4-{i}.json'
        if cache.exists() and json.loads(cache.read_text())['key']==key:
            row=json.loads(cache.read_text())
        else:
            print('long',i,args,flush=True)
            result=model.simulate(deck,*args)
            row=dict(key=key,**result)
            cache.write_text(json.dumps(row,allow_nan=False))
        print('long result',i,row['after']['speaker_V'],row['after']['speaker_J'],row['samples'],flush=True)
        rows.append(row)
    if not indices:
        doc=dict(hardware_verified=False,scope='Quiet cable, held receivers at startup, 1 kΩ source and 500 pF cable. No jack sensing, hardware release, or acoustic limit.',
                 fixture_control=hashes,leg_ohm=leg,source_Vrms=ref,rows=rows)
        (model.E/'long-jack.json').write_text(json.dumps(doc,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':
    run(Path(sys.argv[1]),[int(n) for n in sys.argv[2:]])
