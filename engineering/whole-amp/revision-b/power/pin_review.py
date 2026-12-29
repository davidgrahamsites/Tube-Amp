"""Rebuild the commanded quiet decks. Keep the leakage, detector and dump decisions separate."""
from pathlib import Path
from copy import deepcopy
from itertools import product
import json
import re
import sys
import pin_matrix as matrix
import warm_identity as inputs
from pin_matrix import p
from socket_policy import corners,loss,bias,op,E,read,sha
from rating_windows import LINES,close

THERMAL=25.
SCREENS=8.


def resources(folder,record):
    from rating_windows import DIRS
    for name,digest in record['hashes'].items():
        if name.endswith('.cir'):
            inputs.validate(folder/name,digest)
        else:
            assert any((root/name).is_file() and sha(root/name)==digest for root in [folder,*DIRS]),name


def setup(folder,file,d):
    name=file.stem
    tag=d.get('case_index',d.get('source_index'))
    current=d['variant']
    fault=d['fault']
    when=max(d['observed']['commands_s'].values())
    last=d['attempts'][-1]
    if name.startswith('pin-loss-'):
        kind='earlier'
        src,ref,_=loss.circuit(folder,tag,current)
        seed=None
        a,b=loss.SCENARIOS[current]
    elif name.startswith('pin-corner-'):
        kind=d['mode']
        src,ref,*_=corners.make(folder,tag,current,kind)
        a,b=loss.SCENARIOS[current]
        seed=last['initial_V'] if kind=='low' else None
    elif name.startswith('pin-policy-'):
        kind='policy'
        src,ref,*_=corners.make(folder,tag,'bus','low')
        src=p.allocate(src,current)
        assert d['source']==bias.fixture_hash(src)
        seed=last['seed_V']
        a,b=p.PAIRS[current]
    elif name.startswith('pin-sweep-'):
        kind='matrix'
        key,=[k for k,v in matrix.FAULTS.items() if v==fault]
        src,ref,*_=matrix.base(folder,d['line_V'],key,current)
        assert d['source']==bias.fixture_hash(src)
        seed=last['seed_V']
        a,b=p.PAIRS[current]
    else:raise ValueError(name)
    assert d['line_V']==ref['case']['line']
    if kind!='matrix':assert fault==ref['case']['fault']
    if seed is not None:
        src,n=re.subn(r' v\(hold_cap\)=\S+',f' v(hold_cap)={seed:.12f}',src)
        assert n==1 and abs(seed-d['prior']['first_ic_V']['hold_cap'])<.01
        assert d['prior']['possible_with_cap_error']
        assert 35.<=d['prior']['hold_cap']['min_V']<=35.007
    if kind in ('policy','matrix'):
        assert d['pin_uA']==[a,b] and d['common_uA']==20-a-b and d['common_uA']>=0
    else:
        assert d['allocation_uA']==[a,b]
    assert last['samples']==d['observed']['samples']
    deck=op.primary(src,fault,when,1.,10.)
    digest=bias.fixture_hash(deck)
    assert digest==last.get('deck',last.get('fixture'))
    assert deck.count('/78400')==(0 if kind=='earlier' else 3)
    return kind,[a,b,20-a-b],digest


def reduce(q):
    z=q['observed']
    assert q['release'] is False and q['hardware_verified'] is False
    assert z['initial_error_V']<.01 and z['samples']>40000
    close(z['last_s'],1.8)
    times=z['commands_s']
    assert set(times)=={'A','B'} and times['A']<=times['B']
    close(z['opening_s'],max(times.values())+bias.DELAY)
    assert z['primary_end_Arms']<.0001
    assert set(z['sockets'])=={'a','b'}
    for y in z['sockets'].values():
        close(y['opening']['time_s'],z['opening_s'])
        close(y['command']['time_s'],max(times.values()))
        assert y['command']['JP027_1_V']>=-q.get('cut_V',30.)-.25
        assert max(map(abs,y['deviation'].values()))<2.e-5
        assert bias.FAULT<=y['peak']['time_s']<=1.8
        assert 0<=y['above25']['seconds']<=1.8-bias.FAULT and y['above25']['excess']>=0
        assert (y['above25']['seconds']>0)==(y['peak']['plate_W']>25.)
        for name in ('plate100_W','screen100_W','cathode100_A'):
            assert bias.FAULT<=y[name]['end_s']<=1.8 and y[name]['mean']>=0
            assert y[name]['width_s']==.1
    sides=z['sockets']
    chosen=max(sides,key=lambda k:sides[k]['plate100_W']['mean'])
    def top(fn):return max(fn(v) for v in sides.values())
    plate=top(lambda v:v['plate100_W']['mean'])
    screen=top(lambda v:v['screen100_W']['mean'])
    return dict(line_V=q['line_V'],fault=q['fault'],step_us=q['step_us'],cut_V=q.get('cut_V',30),
       command_delay_ms=(max(times.values())-bias.FAULT)*1000,opening_ms=(z['opening_s']-bias.FAULT)*1000,
       reserve_V=q.get('prior',{}).get('hold_cap',{}).get('min_V'),samples=z['samples'],
       highest_mean_leg='V5' if chosen=='a' else 'V6',plate_W=plate,screen_W=screen,
       max_plate_W=top(lambda v:v['peak']['plate_W']),above_25_s=top(lambda v:v['above25']['seconds']),
       excess_J=top(lambda v:v['above25']['excess']),max_shunt_A=top(lambda v:v['peak_shunt_A']),
       max_grid_V=top(lambda v:v['peak_grid_to_K_V']),remaining_bank_V=z['B_end_V'],
       within_mean_comparison=plate<THERMAL and screen<SCREENS)


def trial(folder,file):
    d=read(file)
    resources(folder,d)
    kind,charges,digest=setup(folder,file,d)
    return dict(file=file.name,group=kind,current_uA=charges,hash=sha(file),fixture=digest,**reduce(d))


def negative():
    sample=read(E/'pin-corner-12-A-low-17.5.json')
    changes=[(('release',),True),(('hardware_verified',),True),(('observed','primary_end_Arms'),.1),
       (('observed','last_s'),1.79),(('observed','opening_s'),1.4),
       (('observed','sockets','b','plate100_W','width_s'),.05),
       (('observed','sockets','a','deviation','grid_A'),.01),
       (('observed','sockets','a','above25','seconds'),0.),
       (('observed','initial_error_V'),.2),(('observed','samples'),100)]
    for route,value in changes:
        q=deepcopy(sample)
        obj=q
        for name in route[:-1]:obj=obj[name]
        assert obj[route[-1]]!=value
        obj[route[-1]]=value
        try:reduce(q)
        except AssertionError:continue
        raise AssertionError(route)
    return len(changes)


CASES={
    'loss':'10:A:35 10:both:35 12:A:35 12:both:35 10:bus:35 12:bus:35'.split(),
    'corner':'12:A:low:35 12:A:low:17.5 12:both:low:35 12:bus:low:35 12:B:low:35 10:A:low:35 10:both:low:35 3:A:low:35 0:A:low:35 3:A:low:17.5 12:A:hot:35 12:A:ref:35 10:A:hot:35 10:A:ref:35 12:A:hot:17.5 12:both:hot:35 12:bus:hot:35 12:B:hot:35'.split(),
    'policy':'12:one:34:35 12:five:30:35 12:two:30:35 3:one:34:35 3:two:30:35 12:two:34:35 12:both:34:35 12:one:33:35 12:one:35:35 12:two:30:17.5 12:one:34:17.5 10:two:30:35 10:one:34:35 0:two:30:35 0:one:34:35 12:left:30:35 12:right:30:35 3:five:30:35 3:two:30:17.5 3:one:34:17.5'.split(),
    'sweep':'242:diode:one 242:diode:two 132:tap:one 132:tap:two 132:diode:two 132:bank:two 235.4:diode:two 220:tap:two 220:diode:two 220:bank:two 120:tap:two 120:diode:two 120:bank:two 198:tap:two 198:diode:two 198:bank:two 108:tap:two 108:diode:two 108:bank:two'.split(),
}

def required():
    for family,tasks in CASES.items():
        for spec in tasks:
            yield E/('pin-'+family+'-'+spec.replace(':','-')+'.json')

def records(folder,complete):
    targets=list(required())
    assert len(targets)==len(set(targets))==63
    rows=[trial(folder,f) for f in targets if f.exists()]
    missing=[f.name for f in targets if not f.exists()]
    lookup={q['file']:q for q in rows}
    sweep=[]
    for line,tag in product(LINES,matrix.FAULTS):
        name=matrix.stored(line,tag,'two').name
        if name not in lookup:continue
        e=lookup[name]
        assert e['line_V']==line and e['fault']==matrix.FAULTS[tag]
        assert e['current_uA']==[2,2,16] and e['cut_V']==30 and e['step_us']==35.
        sweep.append(e)
    pairs=[]
    for a in rows:
        if a['step_us']!=17.5:continue
        b=lookup[a['file'].replace('-17.5.json','-35.json')]
        assert a['fault']==b['fault'] and a['current_uA']==b['current_uA']
        pairs.append(dict(refined=a['file'],original=b['file'],mean_change_W=a['plate_W']-b['plate_W'],
            peak_change_W=a['max_plate_W']-b['max_plate_W'],command_change_ms=a['command_delay_ms']-b['command_delay_ms']))
    for key in ('pin-loss-10-bus-35.json','pin-loss-12-bus-35.json'):
        idx=int(key.split('-')[2])
        old=read(E/'bias-quiet.json')['nominal'][idx]['observed']
        assert abs(max(v['plate_W']['mean100_max_after'] for v in old['tubes'].values())-lookup[key]['plate_W'])<.001
    low=[lookup['pin-corner-12-'+v+'-low-35.json'] for v in ('bus','both','A','B')]
    assert low[0]['plate_W']<25.<low[1]['plate_W']<min(r['plate_W'] for r in low[2:])
    if complete:
        assert len(sweep)==21 and not missing and len(pairs)==7
    return dict(release=False,hardware_verified=False,records=rows,missing=missing,sweep=[q['file'] for q in sweep],
          pairs=pairs,negative_controls=negative(),dose_uA=[2,2,16],samples=sum(q['samples'] for q in rows),
          largest_matrix_mean_W=max(q['plate_W'] for q in sweep),largest_matrix_peak_W=max(q['max_plate_W'] for q in sweep),
          max_screen_W=max(q['screen_W'] for q in sweep),remaining_min_V=min(q['remaining_bank_V'] for q in sweep),
          files={v.name:sha(v) for v in [Path(__file__),Path(inputs.__file__),inputs.INDEX,Path(matrix.__file__),Path(p.__file__),Path(corners.__file__),
                                        Path(loss.__file__),Path(loss.calc.__file__),Path(loss.pw.__file__)]},
          scope='One specific leakage allocation for all three faults. Independent limits, not a proof for every distribution, line, hot bias, tube or timing. No restart evidence.')


if __name__=='__main__':
    assert len(sys.argv)==3 and sys.argv[2] in ('--available','--write','--check')
    q=records(Path(sys.argv[1]),sys.argv[2]!='--available')
    print(len(q['records']),len(q['sweep']),len(q['pairs']),q['largest_matrix_mean_W'],q['largest_matrix_peak_W'])
    if sys.argv[2]!='--available':
        out=json.dumps(q,indent=1,allow_nan=False)+'\n'
        file=E/'grid-faults.json'
        if sys.argv[2]=='--write':file.write_text(out)
        assert file.read_text()==out
