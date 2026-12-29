"""Check the low-level THD dip and compare the two channels at matched output."""
from pathlib import Path
import sys
from capture import verified_deck,record,probe
from schedule import STEPS
import json
from math import sqrt

EXTRA={'clean':(.75,2.6,2.9),'drive':(.18,.2)}
def match(folder):
    original=verified_deck(folder)
    def pair(ch,level):
        for step in STEPS:
            w=record(folder,original,ch,level,step,.05)
            power,thd=probe(w,.05)
            print('match',ch,step,level,power,thd,flush=True)
        return power
    for ch,levels in EXTRA.items():
        for mv in levels:
            pair(ch,mv)
    target=pair('clean',2.)
    previous=.13
    power=pair('drive',previous)
    levels=[]
    for index in range(2):
        if abs(power-target)<.001:
            break
        if index==0:
            level=previous*sqrt(target/power)
        else:
            level=previous+(target-power)*(previous-last)/(power-prior)
        assert .07<level<.22
        last,prior=previous,power
        previous=round(level,7)
        levels.append(previous)
        power=pair('drive',previous)
    (folder/'matches.json').write_text(json.dumps(levels))

if __name__=='__main__':
    match(Path(sys.argv[1]).resolve())
