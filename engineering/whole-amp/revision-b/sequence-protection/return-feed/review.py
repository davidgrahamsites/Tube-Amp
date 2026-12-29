"""Replay the protected J2 study from signed inputs and independent transient receipts."""
import argparse,hashlib,json
from boundary import inputs,E,get,HERE,WHOLE
import stale,detection,charge,input_slew,trips,clamp,standby,ramp_bank,recovery,exercise,feed_loss


def receipt():
    state=inputs()
    fast=detection.evaluate(state,True)
    slow=detection.evaluate(state)
    shared=input_slew.shared()
    details=shared.pop('all_results')
    assert shared['fails_from_C30_alone']==16
    analysis=ramp_bank.supply(state)
    assert analysis['three_open_mA']>fast['steady_limit_mA']
    assert analysis['prior_two_open_mA']>fast['steady_limit_mA']
    ctrl=exercise.check()
    assert ctrl['total']==550 and ctrl['held']==120
    trials,cases=ramp_bank.regression(state)
    assert trials[-1]['started']==192 and trials[-1]['held']==96
    restarts=recovery.validate(get(E/'recovery.json'))
    assert restarts['unprotected_over_bound']==70
    layout=get(E/'placement-check.json')
    layout.pop('detail')
    paths=[E/f for f in ('placement.json','placement-check.json','optical.json',
          'fast.json','clamp.json','recovery.json')]+[
          WHOLE/'mechanical/compact/loom/evidence/routes.json',
          WHOLE/'revision-b/return-control/evidence/fault.json']
    hashes={str(f.relative_to(WHOLE)):hashlib.sha256(f.read_bytes()).hexdigest()for f in paths}
    files=state['source']|hashes
    assert min(r['enable_us']-r['ready_us'] for r in cases if r['enable_us'])>=20000
    slope,rising=stale.edge()
    out=dict(rise_complete=slope,replay=stale.reuse(),source=files,trip=fast,fast=trips.report(fast,get(E/'fast.json')),
             prior=trips.report(slow,get(E/'optical.json')),slow_sense=slow['threshold'],
             clamp=clamp.compare(slow,get(E/'clamp.json')),standby=standby.stopped(state),
             dividers=standby.divider(),staged=charge.compare(state),shared=shared,
             slew=input_slew.switch(state),candidate=analysis,capacitors=trials,
             sequencing=ctrl,restoration=restarts,feed=feed_loss.current(state),positions=layout,
             part_limits_verified=False,controller_built=False,measured=False,release=False)
    return {'rise-cases.json':rising,'study.json':out,'startup-cases.json':cases,'CSET-cases.json':details}


if __name__=='__main__':
    assert __debug__
    flags=argparse.ArgumentParser(description=__doc__)
    flags.add_argument('--save',action='store_true')
    save=flags.parse_args().save
    products=receipt()
    for key,data in products.items():
        text=json.dumps(data,sort_keys=True,indent=1,allow_nan=False)+'\n'
        if save:(E/key).write_text(text)
        assert (E/key).read_text()==text,key
    result=products['study.json']
    for key in ('rise_complete','replay','candidate','sequencing','restoration','feed','positions'):
        print(key,result[key])
