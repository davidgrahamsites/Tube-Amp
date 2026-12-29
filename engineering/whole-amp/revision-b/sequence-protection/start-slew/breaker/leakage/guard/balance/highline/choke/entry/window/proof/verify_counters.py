"""Inject interrupted commits, reset and a single stale retained lane."""
from counter_guard import Retention,Status,LAST
from collections import Counter
from terminal_frames import stream
from itertools import product

def run(rows):
    denied=Counter()
    for n in (1,2,3,4):
        st=Status(n)
        trace=stream(rows[n,1])
        for old in product((None,n-2,n-1,n,LAST,True),repeat=2):
            if old==(n-1,n-1)and all(type(k)==int for k in old):continue
            assert not Retention(*old).reserve(n,n,st)
            denied['stale_lane']+=1
        for a,b in product((n-1,n,None),repeat=2):
            if a==b==n:continue
            r=Retention(n-1,n-1)
            assert not r.reserve(a,b,st)
            assert not r.reserve(n,n,st)
            denied['write']+=1
        for target in range(71):
            for bad in ((n,n-1),(n-1,n),(n-1,n-1)):
                g=Retention(n-1,n-1)
                assert g.reserve(n,n,st)
                for j,pair in enumerate(trace[:target]):
                    assert g.tick((n,n),st,pair)
                if target<70:
                    assert not g.tick(bad,st,trace[target])
                assert not g.take(bad if target==70 else (n,n),st,True,True,True,33000)
                denied['mid_request']+=1
            g=Retention(n-1,n-1)
            assert g.reserve(n,n,st)
            for pair in trace[:target]:
                assert g.tick((n,n),st,pair)
            h=Retention(*g.previous)
            assert not h.take((n,n),st,True,True,True,33000)
            assert not h.reserve(n,n,st)
            denied['reset']+=1
    g=Retention(0,0)
    for n in range(1,5):
        st=Status(n)
        assert g.reserve(n,n,st)
        for pair in stream(rows[n,0]):
            assert g.tick((n,n),st,pair)
        assert g.take((n,n),st,True,True,True,33000)
        assert not g.take((n,n),st,True,True,True,33000)
    # Returning two independent retained stores AND the inputs to the same
    # earlier state still defeats the model. This must remain an explicit hold.
    g=Retention(1,1)
    st=Status(2)
    assert g.reserve(2,2,st)
    for pair in stream(rows[2,0]):assert g.tick((2,2),st,pair)
    assert g.take((2,2),st,True,True,True,33000)
    return dict(blocked=denied,normal=4,common_rollback_not_detected=True)
