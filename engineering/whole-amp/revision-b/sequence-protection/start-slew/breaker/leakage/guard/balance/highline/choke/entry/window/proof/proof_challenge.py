"""Exercise each test input and retain a falsifying example for common-mode faults."""
from ledger_trial import Status,accept,pair,replace
from collections import Counter

def run(good,bad):
    out=Counter()
    options=dict(cut_a=True,cut_b=True,source_off=True,now_ms=11.)
    for epoch,row in enumerate(good,1):
        state=Status(epoch)
        a,b=[pair(row['marks'],key,epoch) for key in 'AB']
        complete=list(zip([state]*5,a,b))
        assert accept(complete,epoch,state,options)
        def reject(key,seq=complete,end=state,opt=options):
            assert not accept(seq,epoch,end,opt),key
            out[key]+=1
        for k in vars(state):
            bad_state=replace(state,**{k:epoch-1 if k=='epoch' else False})
            reject('loss_at_transfer',end=bad_state)
            for n in range(5):
                z=complete[:]
                z[n]=(bad_state,*z[n][1:])
                reject('loss_during_test',z)
        for key in ('cut_a','cut_b','source_off'):
            reject('failed_disconnect',opt=dict(options,**{key:False}))
        for v in [10.99,12.01]:
            reject('bad_transfer_time',opt=dict(options,now_ms=v))
        for n in range(5):
            reject('skipped',complete[:n]+complete[n+1:])
            reject('extra',complete[:n+1]+complete[n:])
            for h,side in enumerate([a,b],1):
                for key,changes in [
                    ('stale',dict(epoch=epoch-1)),('wrong_id',dict(source='BA'[h-1])),
                    ('early',dict(end_ms=side[n].end_ms-.1)),('not_alive',dict(alive=False)),
                    ('bad_voltage',dict(voltage=(float('nan'),0.))),
                    ('bad_current',dict(milliamps=(2.,-2.)))
                ]:
                    z=complete[:]
                    item=list(z[n])
                    item[h]=replace(side[n],**changes)
                    z[n]=tuple(item)
                    reject(key,z)
        for h in (1,2):
            for k in ('voltage','milliamps'):
                for n in range(5):
                    frozen=getattr(complete[n][h],k)
                    seq=[]
                    for step in complete:
                        vals=list(step)
                        vals[h]=replace(step[h],**{k:frozen})
                        seq.append(tuple(vals))
                    reject('frozen_'+k,seq)
        for fault in bad:
            x,y=[pair(fault['marks'],key,epoch)for key in 'AB']
            reject('left_only',list(zip([state]*5,x,b)))
            reject('right_only',list(zip([state]*5,a,y)))
        # Inject the same plausible history into both inputs and deliberately
        # mark it fresh. No status-only observer can distinguish the replay.
        weld=next(v for v in bad if v['case'][0]=='weld1')
        fault_data=[pair(weld['marks'],side,epoch)for side in 'AB']
        assert not accept(list(zip([state]*5,*fault_data)),epoch,state,options)
        last=good[epoch%len(good)]
        archived=[pair(last['marks'],side,epoch-1)for side in 'AB']
        reject('old_record',list(zip([state]*5,*archived)))
        forged=[[replace(r,epoch=epoch)for r in channel]for channel in archived]
        assert accept(list(zip([state]*5,*forged)),epoch,state,options)
    return dict(accepted=len(good),rejected=dict(out),negative_checks=sum(out.values()),
                both_forged_can_pass=True,proof_expires_ms=12.,cutoff_hardware=False)
