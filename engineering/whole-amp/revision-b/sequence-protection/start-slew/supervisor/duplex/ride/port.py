"""Replay the existing FB-501 complete feed at the rapid-loss interface."""
from pathlib import Path
import json
import sys
ROOT=Path(__file__).resolve().parent
SRC=ROOT.parents[2]/'breaker/leakage'
saved=sys.path[:]
try:
    sys.path.insert(0,str(SRC))
    import solve
    import gate
finally:
    sys.path[:]=saved


def tests():
    trials=[]
    for lane in (0,1):
        old=json.loads((SRC/f'evidence/final-{lane}.json').read_text())
        # Same high voltage and opposite surviving shunt. Force the downstream
        # reserve current veto off so a rapid response has to come from loss.
        candidates=[r for r in old if r['group']=='archived' and r['p']['v']==267. and
                    r['p']['delay']==10 and r['p']['replay'].get('law')=='fet' and r['p']['replay']['event']=='guard']
        assert candidates
        source=candidates[0]
        p=source['p']
        for delay in (10,.70):
            item=dict(p,delay=delay,replay=dict(p['replay'],monitor=delay),oc=False,step=25)
            out=solve.one(item)
            assert out['feed_us']<150 and out['worst_uA']<100
            trials.append(dict(lane=lane,source_index=source['i'],**out))
    assert {r['p']['replay']['fail'] for r in trials}=={'A','B'}
    return trials

if __name__=='__main__':print(json.dumps(tests(),allow_nan=False))
