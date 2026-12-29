"""Two permission paths. Either local shunt may stop the main switch."""
from itertools import product

INPUTS=('raw','logic','reference','control','mid_low','mid_high',
        'slow_logic','slow_reference','slow_control')
STAGES=INPUTS+('combine','clear','q','link')
BANKS=('left','right')


def path(missing,forced,edges):
    # Each bank has a distinct pickup, logic package, latch, link and shunt.
    # A forced-high stage masks only its own input, unless forced at a later stage.
    q=previous=False
    run=[]
    for fault,arm,qualified in edges:
        contacts=[not fault or name!=missing or forced==name for name in INPUTS]
        healthy=all(contacts) or forced=='combine'
        clear=not (healthy or forced=='clear')
        if clear:q=False
        elif arm and not previous:q=bool(qualified)
        if forced=='q':q=True
        run.append(bool(q or forced=='link'))
        previous=arm
    return run


def exercise():
    # A rising request arrives with the fault. Hold it through recovery.
    seq=[(0,0,1),(0,1,1),(0,0,1),(1,1,1),(1,1,1),(0,1,1),(0,0,1),(0,1,1)]
    expected=[False,True,True,False,False,False,False,True]
    assert path('raw',None,seq)==expected
    assert not any(path('raw',None,[(1,1,1),(0,1,1),(0,0,1),(0,1,0)]))
    single=[]
    for loss,stage,side in product(INPUTS,STAGES,BANKS):
        lanes=[path(loss,stage if side==bank else None,seq) for bank in BANKS]
        # This Boolean observer is not a common gate. Both physical feeds
        # must remain energized for both independent shunts to stay blocked.
        enabled=[left and right for left,right in zip(*lanes)]
        assert enabled==expected
        single.append(dict(input=loss,stage=stage,side=side,one_held=any(v[3] for v in lanes)))
    both=[]
    for loss,stage in product(INPUTS,STAGES):
        left=path(loss,stage,seq)
        right=path(loss,stage,seq)
        if left[3] and right[3]:
            both.append([loss,stage])
    assert len(both)==len(INPUTS)*5
    # Deliberately suppress all four duplicated control stages in the
    # comparison where a single shared control could override both legs.
    prior=[s for s in both if s[0]==s[1] and s[0] in INPUTS[:6]]
    assert len(prior)==6
    return dict(single=len(single),one_side_override=sum(r['one_held'] for r in single),
                shared=len(INPUTS)*len(STAGES),both_permitted=both,
                masked_prior_inputs=prior,sequence=seq,expected=expected,controls=single[-1])
