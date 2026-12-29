"""Find the input-power constraint that wire resistance alone cannot settle."""
import json
from itertools import product
from heater_feed import LOADS, PROFILES, REV, simulate


def sweep():
    rows = []
    for ac,dc in product((5,15,25,30,35,40,50,60,80,100,125), (0,75)):
        # These two distinct cases bound the saved 448-row study.
        pair = [simulate(i,j,47000,(ac,dc),1.05) for i,j in ((7,1),(0,0))]
        rows.append(pair)
        print(ac, dc, pair[0]['trough_V'], pair[1]['winding_A'], flush=True)
    return rows


def corner(i,j,ac,dc):
    # Find the last passing input power for this particular source and load.
    def at(p, step=2e-5):
        return simulate(i,j,47000,(ac,dc),p/9.946125,dt=step)
    lo,hi = 9.,13.5
    low,high=at(lo),at(hi)
    assert low['within'] and not high['within'], (low,high)
    for _ in range(11):
        mid=(lo+hi)/2
        if at(mid)['within']:
            lo=mid
        else:
            hi=mid
    return dict(coarse_W=[lo,hi], fine=[at(p,5e-6) for p in (lo-.01,hi+.01)])


def main():
    dest=REV/'evidence'
    prev=json.loads((dest/'heater-edges.json').read_text())
    old=LOADS[:]
    LOADS[:]=prev['loads']
    try:
        assert json.loads(json.dumps(PROFILES))==prev['profiles']
        samples=sweep()
        bounds=[]
        for ac,dc in product([30,35,40],[25,75]):
            run=[corner(i,j,ac,dc) for i,j in ((7,1),(0,0))]
            bounds.append(run)
            print('power',ac,dc,*[r['coarse_W'] for r in run],flush=True)
        # Check a round-number power ceiling over all seven line settings.
        ceiling=9.90
        warm=[]
        for ac,dc in product((30,40),(25,75)):
            warm.extend(simulate(i,j,47000,(ac,dc),ceiling/9.946125)
                        for i,j in product(range(len(LOADS)),range(len(PROFILES))))
            print('confirm',ac,dc,len(warm),sum(r['within'] for r in warm),flush=True)
        result=dict(hardware_verified=False, loads=LOADS[:], profiles=PROFILES,
            method='Recheck the prior two limiting cases at 105% power. Reject a pair if either fails. No interpolation or monotonicity credit. Recheck 9.9 W at every original combination.',
            samples=samples, search=bounds, ceiling_W=ceiling, cases=warm)
        assert len(warm)==224
        (dest/'heater-window.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    finally:
        LOADS[:]=old


if __name__=='__main__':main()
