"""Fix only the external comparison voltage after the 1470 pF 1 kHz model miss."""
from pathlib import Path
from unittest.mock import patch
import json
import sys
import filter_swap as v
from filter_swap import E,c,p,g,off,sha,read,common,digest
from rating_windows import files,close,pair

BASE=E/'combined-offCguard-220.json'
SWAP=E/'filter-swap-220.json'
OUT=E/'filter-rating-220.json'


def reference():
    ident=v.identify()[220]
    base=read(BASE)
    alt=read(SWAP)
    files(alt['hashes'])
    assert not alt['hardware_verified'] and not alt['release'] and alt['line_V']==220
    assert alt['hashes'][BASE.name]==sha(BASE)==ident['origin']
    assert pair(alt['runs'],base['drive_mVpk'])==ident['sha256']['filter']
    assert pair(base['runs'][-2:],base['drive_mVpk'])==ident['sha256']['resistor']
    checks=c.r.assess(*alt['runs'])
    assert alt['checks']==checks and not checks['meets_25W'] and checks['below_5pct']
    assert alt['current']==common([q['steady_winding_sensor'] for q in alt['runs']],220)
    seed=base['runs'][-1]['initial_slow_nodes_V']
    for old,new,record in zip(base['runs'][-2:],alt['runs'],alt['changes'],strict=True):
        assert old['initial_slow_nodes_V']==new['initial_slow_nodes_V']==seed
        close(c.r.power(new)-c.r.power(old),record['change_W'])
        for name,diff in record['delta_Vrms'].items():
            def rms(r):return r['steady_winding_sensor']['stress'][-1][name]['rms']
            close(rms(new)-rms(old),diff)
    # Use the same starting sensitivity as the original 220 V search. No
    # trimmer, winding, capacitor, feedback or warm condition is changed.
    target=base['drive_mVpk']+(25.-c.r.power(alt['runs'][-1]))/5.
    assert 9.680<target<9.681
    return base,alt,seed,target,ident


def job(folder,step,solve):
    base,alt,seed,drive,ident=reference()
    assert step in (128,256)
    extra=tuple(q for q in g.model.NODES+g.NAMES if q not in p.LATE+p.rated.NODES)
    with patch.dict(c.OPTIONS,{v.KEY:g.model.VERSIONS['C']}),patch.object(c,'NET',g.model.trial_input),\
         patch.object(p,'net',v.model),patch.object(p,'capture',g.measure),\
         patch.object(p,'LATE',p.LATE+extra),patch.object(p.rated,'run_transient',off.checked):
        deck=v.model(folder,220,v.KEY)
        assert digest(deck,base['drive_mVpk'],seed)==ident['sha256']['filter']
        stamp=digest(deck,drive,seed)
        if not solve:return stamp
        print('filter_level.py',step,drive,stamp,flush=True)
        part=E/f'filter-level-220-{step}.json'
        if part.exists():
            q=read(part)
            assert q['stamp']==stamp and q['hashes'][Path(__file__).name]==sha(__file__)
            return stamp
        row=p.analyze(folder,220,drive,seed,step,loop=v.KEY)
        assert row['applied_deck_sha256']==stamp and row['steps_per_cycle']==step
        paths=[BASE,SWAP,Path(__file__),Path(v.__file__)]
        q=dict(release=False,hardware_verified=False,line_V=220,stamp=stamp,run=row,
               hashes={k.name:sha(k) for k in paths},purpose='One time step only. Compare both before drawing a conclusion.')
        tmp=part.with_suffix('.pending')
        tmp.write_text(json.dumps(q,indent=1,allow_nan=False)+'\n')
        tmp.replace(part)
    return stamp


def combine(folder):
    base,alt,seed,drive,ident=reference()
    stamp=job(folder,128,False)
    rows=[]
    paths=[SWAP,BASE,Path(__file__)]
    for step in (128,256):
        f=E/f'filter-level-220-{step}.json'
        q=read(f)
        files(q['hashes'])
        assert q['stamp']==stamp and q['line_V']==220 and not q['release'] and not q['hardware_verified']
        assert q['run']['initial_slow_nodes_V']==seed
        paths.append(f)
        rows.append(q['run'])
    assert pair(rows,drive)==stamp
    limits=c.r.assess(*rows)
    close(abs(25-c.r.power(rows[-1]))+limits['step_delta_W']+limits['drift_W'],limits['upper_error_W'])
    trial=common([k['steady_winding_sensor'] for k in rows],220)
    assert limits['meets_25W']==(limits['upper_error_W']<=.025)
    return dict(hardware_verified=False,release=False,runs=[f.name for f in paths[-2:]],line_V=220,
       pickup_before_mVpk=base['drive_mVpk'],pickup_after_mVpk=drive,
       resistor_reference=base['checks'],original_level=alt['checks'],new_level=limits,
       new_fundamental_W=c.r.power(rows[-1]),new_total_W=rows[-1]['last_four_100ms'][-1]['total_AC_W'],
       new_stress=trial,sha256=stamp,hashes={f.name:sha(f) for f in paths},
       scope='Same R909, 820 pF and 1470 pF. Adjust the pickup generator only. One warm 1 kHz 8 ohm comparison at 220 V. No retuning of the filter. No full-range choice or physical approval.')


if __name__=='__main__':
    folder=Path(sys.argv[1])
    mode=sys.argv[2]
    if mode in ('--check','--write'):
        result=combine(folder)
        raw=json.dumps(result,indent=1,allow_nan=False)+'\n'
        if mode=='--write':OUT.write_text(raw)
        assert OUT.read_text()==raw
        print(result['new_level'])
    else:
        print(job(folder,int(mode.rstrip('P')),not mode.endswith('P')))
