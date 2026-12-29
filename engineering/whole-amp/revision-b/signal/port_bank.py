"""Build a disposable, content-addressed set of five-port measurements for each idle deck."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import numpy as np
import ports as pr
import norton

p=pr.p


def key(d,ppd):
    digest=sha256((p.fixture_hash(d)+str(ppd)).encode())
    for module in (pr,p,p.ac,norton):
        digest.update(Path(module.__file__).read_bytes())
    return digest.hexdigest()


def get(folder,d,ppd=120,*,create=False):
    label=key(d,ppd)
    path=folder/('ports-'+label+'.npz')
    if not path.is_file():
        if not create:raise FileNotFoundError(path)
        amp,receiver=norton.split(d)
        eq=norton.equivalent(folder,receiver,ppd)
        f,z,dc,error=pr.basis(amp,ppd,eq)
        with path.with_suffix('.part').open('wb') as out:
            np.savez(out,f=f,z=z,dc=json.dumps(dc),error=error,key=label)
        path.with_suffix('.part').replace(path)
    with np.load(path,allow_pickle=False) as data:
        assert str(data['key'])==label and np.isfinite(data['z']).all()
        return data['f'],data['z'],json.loads(str(data['dc'])),float(data['error'])


def read(folder,line):
    return json.loads((folder/f'idle-{line}.json').read_text())


def build(folder,line,ppd=120,version='bridge'):
    point=read(folder,line)
    assert str(line)==str(point['line_V'])
    source,copper=p.source(folder,point,version)
    family=p.options(source,copper,True)
    # Check all winding transfers before loading any valve models.
    for idx in (3,7,0,1,2,4,5,6,8,9,10,11,12,13):
        w,d,err=family[idx]
        print(line,idx,w['tap'],round(w['cap_pF']),err,flush=True)
        f,z,dc,shift=get(folder,d,ppd,create=True)
        assert shift<1e-5 and len(f)==8*ppd+1
        print('checked',idx,key(d,ppd),dc['pi_p1'],dc['ot_pa'],flush=True)


if __name__=='__main__':
    build(Path(sys.argv[1]),sys.argv[2],int(sys.argv[3]) if len(sys.argv)>3 else 120)
