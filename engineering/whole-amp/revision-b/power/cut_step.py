"""Compare coordinated and failed preamp cutoff at several accepted step ceilings."""
from pathlib import Path
import json
import sys
from hashlib import sha256
import cut_trip as trial


def run(folder):
    tests=[(0.,False,True,30.),(0.,True,True,25.),(0.,True,True,15.),
           (0.,False,True,20.),(8.,True,True,30.),(0.,True,False,30.),(0.,False,True,25.)]
    events=[trial.one(folder,args) for args in tests]
    result=dict(hardware_verified=False,release=False,events=events,
        method='Same cutoff and fault commands as cut_trip.py. Use other time-step limits. Include the first limit and rejected controls.',
        sources={p.name:sha256(p.read_bytes()).hexdigest() for p in
              (Path(__file__),Path(trial.__file__),Path(trial.f.__file__),Path(trial.op.__file__),folder/'us1m')})
    (trial.m.OUT/'cut-step.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
