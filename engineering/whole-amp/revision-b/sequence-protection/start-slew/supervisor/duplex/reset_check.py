"""Recalculate the replacement 5 V supervisor and verify the independent startup tests."""
import argparse
import json
from hashlib import sha256
from itertools import product
from pathlib import Path
import dual
import rearm
import window

ROOT=Path(__file__).resolve().parent


def replay_latches():
    # Two physical active-low supervisor outputs enter different latch paths.
    # Keep the old nine-input checks and add the new detector per lane.
    inputs=dual.INPUTS+('adjustable',)
    stages=inputs+('combine','clear','q','link')
    prior=dual.INPUTS
    seq=[(1,1,0),(0,1,0),(0,0,0),(0,1,0),(0,0,1),(0,1,1),
         (0,0,1),(1,1,1),(1,1,0),(0,1,0),(0,0,0),(0,1,0),(0,0,1),(0,1,1)]
    expected=[0,0,0,0,0,1,1,0,0,0,0,0,0,1]
    total,masked,common=0,0,0
    try:
        dual.INPUTS=inputs
        for loss,stage,side in product(inputs,stages,(0,1)):
            channels=[dual.path(loss,stage if side==i else None,seq) for i in (0,1)]
            assert [int(x and y) for x,y in zip(*channels)]==expected
            total+=1
            masked+=int(any(c[7] for c in channels))
            if side==0:
                common+=int(channels[0][7])
    finally:
        dual.INPUTS=prior
    assert (total,masked,common)==(280,100,50)
    return dict(single=total,one_side_held=masked,both_held=0,common_attempts=total//2,
                common_misses=common,stimulus=seq,allowed=expected)


def result():
    profiles=window.profiles()
    limits=window.branches()
    ct=window.release()
    fixtures=rearm.supplier()
    assert len(fixtures)==10 and sum(not x['reset_by_4p5'] for x in fixtures)==2
    waits=[t for r in fixtures for t in r['release_from_nominal_ms']]
    refinement=max(abs(x['time_ms']-y['time_ms'])*1e3 for coarse,fine in zip(fixtures[::2],fixtures[1::2])
                   for x,y in zip(coarse['edges'],fine['edges']))
    assert refinement<10
    earliest=min(x['min_fall_V'] for x in profiles.values())
    highest=max(x['max_rise_V'] for x in profiles.values())
    ready=max(highest,limits['direct']['ready_V'],limits['precision']['ready'])
    assert ready<4.73 and earliest>4.52
    # 10.2 kΩ up and 100 kΩ down at the reset source. Reserve the earlier
    # 30 µA leakage and verify the powered 5 V output buffer separately.
    taps=2*(max(d['max_tap_mA'] for d in profiles.values())+
            sum(5250/((top+10000)*.9975) for top in (26100,27400)))
    reset_sink=2*ct['sink_max_mA']
    sources=[rearm.SRC,rearm.CONTRACT,rearm.MODEL,ROOT.parent/'envelope.py',ROOT.parent/'evidence/supervisor.json',
             *[ROOT/name for name in ('rearm.py','window.py','limits.py','dual.py','reset_check.py')]]
    return dict(task='FB-501 replacement sensitivity only',hardware_verified=False,
                profiles=profiles,branches=limits,reset_release=ct,logic=replay_latches(),
                min_fall_V=earliest,max_restart_V=highest,all_ready_V=ready,margin_after_noise_mV=1000*(4.73-ready),
                sense_pair_mA=taps,reset_low_pair_mA=reset_sink,
                max_refinement_difference_us=refinement,release_range_ms=[min(waits),max(waits)],fixtures=fixtures,
                sha256={str(p.relative_to(rearm.WHOLE)):sha256(p.read_bytes()).hexdigest() for p in sources})


def main():
    p=argparse.ArgumentParser()
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument('--save',action='store_true')
    group.add_argument('--check',action='store_true')
    args=p.parse_args()
    output=ROOT/'evidence'/'reset.json'
    receipt=result()
    text=json.dumps(receipt,indent=2,allow_nan=False)+'\n'
    if args.save:output.write_text(text)
    else:assert output.read_text()==text
    print('5 divider profiles, 256 fast corners, 8192 repeated slow corners, 16 CT cases, 24 ramps, 10 TI runs')
    print('280 single overrides, 140 paired controls')
    print({k:r for k,r in receipt.items() if k not in ('profiles','branches','fixtures','sha256','logic')})

if __name__=='__main__':main()
