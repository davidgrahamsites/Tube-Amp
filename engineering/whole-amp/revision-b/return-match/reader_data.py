"""Store only the simulation inputs needed by the offline reader. Keep calculator controls separate."""
from pathlib import Path
import json
import sys
import numpy as np
import grid
from grid import ac,direct,spread,sha,E

OUT=E/'pair-reader.js'


def select():
    rows,_=grid.anchors()
    def circuit(z):
        return {k:z[k]for k in ('hz','Y_S','R_ohm')}
    return [dict(id=r['case'],base=r['baseline_Vpk'],ref=r['initial']['checks'][0]['settings'],
           cold=circuit(r['initial']),hot=circuit(r['final']),limits=r['limits_V'])for r in rows]


def tests():
    rows,_=grid.anchors()
    edge=np.round(ac.make(ac.PARTS,(-1.,0.,1.)),9)
    rng=np.random.default_rng(2571)
    wide=rng.uniform(edge.min(axis=0),edge.max(axis=0),(25,4))
    options=np.array([r['initial']['checks'][0]['settings']for r in rows])
    parts=np.unique(np.vstack([edge,wide,options]),axis=0)
    for cal in (True,False):
        v,margin,im,g=np.array([spread.estimate(r,parts,cal)for r in rows]).transpose(1,0,2)
        for i,p in enumerate(parts):
            yield dict(calibrate=cal,legs=p.tolist(),low=float(v[:,i].min()),high=float(v[:,i].max()),
                     guard=float(margin[:,i].min()),common=float(im[:,i].max()),levels=v[:,i].tolist())


def make():
    doc=dict(terms=select(),source=sha(direct.OUT),script=sha(Path(__file__)),hardware_verified=False,release=False)
    return 'window.returnPairs='+json.dumps(doc,separators=(',',':'),allow_nan=False)+';\n'


if __name__=='__main__':
    if '--tests'in sys.argv:print(json.dumps(list(tests()),allow_nan=False))
    elif '--check'in sys.argv:assert OUT.read_text()==make()
    else:OUT.write_text(make())
