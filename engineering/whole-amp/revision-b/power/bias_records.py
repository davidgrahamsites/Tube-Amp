"""Collect solved quiet bias events. Rebuild each source and check both initialization records."""
from hashlib import sha256
from pathlib import Path
import sys
import json

import bias_initial as initial
import seed_alternate as charge
from bias_initial import op,bias,nr,latency

FILES=(initial,charge,op,op.transition,bias,nr,latency,bias.hold)


def hashes():
    paths=[Path(__file__),bias.m.OUT/'bias-ic.json']+[Path(mod.__file__) for mod in FILES]
    return {f.name:sha256(f.read_bytes()).hexdigest() for f in paths}


def confirm(index,d,record,smooth):
    case=record.get('case') or record['key']['case']
    trip=record['trip']
    obs=record['observed']
    assert set(trip['commands_s'])=={'A','B'}
    when=max(trip['commands_s'].values())
    assert abs(obs['open_s']-when-bias.DELAY)<1e-9
    assert obs['stop_s']==case.get('end',1.8)
    assert not obs['monitor_permits_restart']
    check=[]
    for at,digest,step in [(None,trip['sha256'],trip['step_s']),(when,obs['hash'],obs['step_s'])]:
        deck=op.primary(d,case['fault'],at,1.,10.) if smooth else bias.fault_deck(d,case['fault'],at)
        assert bias.fixture_hash(deck)==digest,(index,at,digest)
        z=initial.native(deck,step)
        assert z['match'],(index,at,z)
        check.append(dict(step_s=step,command_s=at,deck=digest,**z))
    return dict(index=index,smooth=smooth,case=case,verification=check,trip=trip,observed=obs)


def build(folder):
    base=bias.m.OUT/'bias-ic.json'
    src=json.loads(base.read_text())
    assert len(src['rows'])==79 and src['failed']==[50,76,78]
    for f,digest in src['sources'].items():assert digest==hashes()[f]
    quiet=[]
    for i in range(16):
        print('recheck',i,flush=True)
        d,_=initial.source(folder,i,False)
        item=confirm(i,d,initial.prior(folder,i),True)
        for j in range(2):
            assert src['rows'][2*i+j]['key']['deck']==item['verification'][j]['deck']
        quiet.append(item)
    low=[]
    for i in (1,2,0,3):
        v=quiet[i]['case']['line']
        for seed in ('hold','both'):
            print('low',i,seed,flush=True)
            d,_=initial.source(folder,i,False,seed)
            item=confirm(i,d,charge.run(folder,v,seed=='both'),True)
            item.update(seed=seed)
            low.append(item)
    shorter=[]
    for step in (35e-6,17.5e-6):
        item=nr.run(folder,step,.92,.0005)
        d=op.idle_only(bias.protected((folder/'basis-235.4.cir').read_text(),0.))
        shorter.append(confirm(13,d,item,True))
    assert len(quiet)==16 and len(low)==8 and len(shorter)==2
    result=dict(hardware_verified=False,release=False,hashes=hashes(),
        scope='Quiet reduced fixture. No startup proof. Maximum observed powers include a 100 ms backward-looking moving average on a 20 us grid. A no-reserve model after reversal is outside the operating range. Verify short starts separately at both actual steps.',
        nominal=quiet,low=low,no_reserve_short=shorter)
    (bias.m.OUT/'bias-quiet.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    print('confirmed',len(quiet),len(low),len(shorter),flush=True)


if __name__=='__main__':build(Path(sys.argv[1]))
