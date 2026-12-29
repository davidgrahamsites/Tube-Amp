"""Exercise the actual thermal reader's electrical functions. Do not build a temperature grid."""
from pathlib import Path
from itertools import combinations
import json
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"heat"))
from transfer import path_table,weights


def read(f):
    return json.loads(f.read_text())


def verify(folder):
    foil = read(folder/"main-foil.json")
    ports = read(folder/"main-ports.json")
    geo = read(folder/"main-geometry.json")
    rows = foil["groups"]
    rows["GND"] = read(folder/"main-plane.json")["group"]
    minimum = 1.e9
    tests = 0
    with np.load(folder/"main-ports.npz",allow_pickle=False) as tables:
        for name,row in rows.items():
            single = path_table(row)
            assert np.isfinite(single).all()
            data = tables[name] if name in tables.files else single
            assert data[:,1].min()>=0 and data[:,1].max()<len(geo["layers"])
            barrels = data[:,0]>0
            assert np.all(data[barrels,1]<len(geo["layers"])-1)
            x,y = [np.where(barrels,v,.5*(v+.5)) for v in (data[:,2],data[:,3])]
            for xx,yy,r in geo["edge_circles"]:
                gap = float(np.min(np.hypot(x-xx,y-yy))-r)
                minimum = min(gap,minimum)
                assert gap>0,(name,xx,yy,gap)
            if name not in tables.files:
                amps = row["calculation_A"]
                q,p = weights(name,None,amps,None)
                result = data[:,4:]@q
                assert min(result)>-1.e-12 and abs(sum(result)-row["watts"])<max(1.e-12,row["watts"]*1.e-6)
                tests += 1
                continue
            group = ports["groups"][name]
            unit = np.eye(len(group["sinks"]))
            vectors = list(unit)
            for a,b in combinations(unit,2):
                vectors.extend((a+b,a-b))
            for trial in vectors:
                q,p = weights(name,group,trial,None)
                result = data[:,4:]@q
                assert min(result)>-1.e-12 and abs(sum(result)-p)<max(1.e-10,1.e-4*p)
                tests += 1
    print("vent_reader.py  /  heat reader checks",tests,"closest transfer center to vent edge mm",minimum)


if __name__=="__main__":
    verify(Path(sys.argv[1]))

