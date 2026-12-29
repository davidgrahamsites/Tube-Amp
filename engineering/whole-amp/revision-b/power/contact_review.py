"""Separate primary contact lag, mains phase and the short screen discharge comparison."""
from pathlib import Path
import sys
import json
from math import cos,pi
from copy import deepcopy
import contact_wait as lag
import contact_screen as delayed
from contact_wait import long,source,close,gate,read,sha,E

def result(record,meta,at,end,command):
    assert all(record[k]==v for k,v in meta.items())
    prior=record['prior']
    assert prior['possible_with_cap_error'] and 35<=prior['hold_cap']['min_V']<=35.007
    senses=gate.phase_bounds(record['phases'])
    obs=record['observed']
    close(command,senses['B'])
    assert senses['A']>at and senses==obs['commands_s']
    close(obs['last_s'],end)
    close(obs['opening_s'],command+.001*meta['contact_ms'])
    assert obs['samples']>20000 and obs['initial_error_V']<.01
    assert 0<=obs['primary_end_Arms']<1.e-4 and obs['B_end_V']>0
    cutoff=record['cutoff']
    assert cutoff['quality']=='accepted' and cutoff['body_present'] is True
    assert 0.<=cutoff['max_equation_error_A']<.0001
    close(cutoff['off_time_s'],command+.00015)
    for leg,uA in [('a',20.),('b',0.)]:
        a=obs['sockets'][leg]
        close(a['command']['injection_uA'],uA)
        close(a['command']['time_s'],command)
        close(a['opening']['time_s'],obs['opening_s'])
        assert max(map(abs,a['deviation'].values()))<2.e-5
        assert at<=a['peak']['time_s']<=end
        assert 0<=a['above25']['seconds']<=end-at
        assert (a['above25']['seconds']>0.)==(a['peak']['plate_W']>25.)
        for k in ('plate100_W','screen100_W','cathode100_A'):
            assert at<=a[k]['end_s']<=end and a[k]['width_s']==.1 and a[k]['mean']>0
    a=obs['sockets']['a']
    assert a['plate100_W']['mean']>=obs['sockets']['b']['plate100_W']['mean']
    return dict(line_V=meta['line_V'],fault=meta['fault'],shift_deg=meta.get('shift_deg',0),
        contact_ms=meta['contact_ms'],step_us=meta['step_us'],samples=obs['samples'],end_s=end,
        command_s=command,request_ms=1000*(command-at),opening_ms=1000*(obs['opening_s']-at),
        reserve_V=prior['hold_cap']['min_V'],storage_V=obs['B_end_V'],source_V=a['command']['JP027_1_V'],
        plate_W=a['plate100_W']['mean'],peak_W=a['peak']['plate_W'],peak_after_ms=1000*(a['peak']['time_s']-command),
        window_after_ms=1000*(a['plate100_W']['end_s']-command),at_open_W=a['opening']['plate_W'],
        above25_ms=1000*a['above25']['seconds'],excess_J=a['above25']['excess'],
        screen_W=max(y['screen100_W']['mean'] for y in obs['sockets'].values()))


def control(folder,spec):
    raw,ref,nodes,meta=lag.prepare(folder,spec)
    f=lag.path(spec)
    q=read(f)
    close(q['source_at_fault_V'],-meta['line_V']*2**.5*cos(meta['shift_deg']*pi/180.),.01)
    seed=meta['initial_V']
    when=meta['initial_request_s']
    assert 1<=len(q['attempts'])<=6
    for a in q['attempts']:
        close(seed,a['seed_V'])
        close(when,a['guess_s'])
        assert source.bias.fixture_hash(lag.deck(raw,meta,when,seed))==a['fixture']
        when=a['indicated_s']
        error=source.floor.TARGET-a['reserve_V']
        if abs(error)>.0025:seed-=error*lag.np.exp((meta['fault_s']-.05)/.8)
    close(a['reserve_V'],q['prior']['hold_cap']['min_V'])
    close(a['guess_s'],when)
    assert a['samples']==q['observed']['samples']
    r=result(q,meta,meta['fault_s'],1.8,when)
    r.update(file=f.name,sha256=sha(f),line_at_start_V=q['source_at_fault_V'],fixture=a['fixture'])
    return r


def screen(folder,spec,controls):
    _,_,_,meta=delayed.prepare(folder,spec)
    f=delayed.output(spec)
    q=read(f)
    r=result(q,meta,.8,q['command_s']+.18,meta['command_s'])
    gate.discharge(q['dump'],q['command_s'],'slow',r)
    key=f"{meta['line_V']}:{meta['tag']}:0:40"
    base=controls[key]
    assert meta['parent']==base['fixture']
    close(r['command_s'],base['command_s'])
    close(r['source_V'],base['source_V'],.001)
    assert base['window_after_ms']<=180 and base['peak_after_ms']<=180
    r.update(file=f.name,sha256=sha(f),fixture=meta['fixture'],parent=key,
        mean_delta_W=r['plate_W']-base['plate_W'],peak_delta_W=r['peak_W']-base['peak_W'])
    return r


def negative(folder):
    spec='242:bank:0:40'
    q=read(lag.path(spec))
    _,_,_,meta=lag.prepare(folder,spec)
    command=q['attempts'][-1]['indicated_s']
    edits=[(('release',),True),(('hardware_verified',),True),(('contact_ms',),20),
           (('shift_deg',),90),(('prior','hold_cap','min_V'),34.999),
           (('cutoff','quality'),'reject'),(('observed','primary_end_Arms'),.01),
           (('observed','sockets','a','command','injection_uA'),0),
           (('observed','sockets','b','screen100_W','width_s'),.08),
           (('phases',3,'details','A','increase_V'),0.),
           (('observed','opening_s'),command+.02)]
    for keys,value in edits:
        z=deepcopy(q)
        v=z
        for k in keys[:-1]:v=v[k]
        assert v[keys[-1]]!=value
        v[keys[-1]]=value
        try:result(z,meta,.8,1.8,command)
        except AssertionError:continue
        raise AssertionError(keys)
    return len(edits)


def report(folder,complete):
    off={}
    on={}
    missing=[]
    for spec in lag.SPEC:
        if not lag.path(spec).exists():
            missing.append(spec)
            continue
        off[spec]=control(folder,spec)
    for spec in delayed.SPECS:
        if not delayed.output(spec).exists():
            missing.append(spec)
            continue
        on[spec]=screen(folder,spec,off)
    original=long.review(folder)
    assert original==read(E/'grid-long.json')
    table=[]
    for base in original['rows']:
        l,tag,_,_=base['spec'].split(':')
        if tag=='tap':continue
        key=l+':'+tag+':'
        series={0:base['plate_W']}
        time={20:base['plate_W']}
        for spec,r in off.items():
            if not spec.startswith(key):continue
            if r['shift_deg']:series[r['shift_deg']]=r['plate_W']
            else:
                close(r['command_s'],base['command_s'])
                time[r['contact_ms']]=r['plate_W']
        row=dict(line_V=int(l),fault=base['fault'],angle_W={str(k):v for k,v in sorted(series.items())},
                 delay_W={str(k):v for k,v in sorted(time.items())})
        if key+'35' in on and key+'17.5' in on:
            x,y=on[key+'35'],on[key+'17.5']
            assert x['fixture']==y['fixture']
            row.update(assisted_W=y['plate_W'],assisted_peak_W=y['peak_W'],step_difference_W=y['plate_W']-x['plate_W'],
                energy_difference_J=y['dump_B_J']-x['dump_B_J'])
        table.append(row)
    if complete:assert not missing and len(off)==24 and len(on)==8 and len(table)==4,missing
    files=[Path(__file__),Path(lag.__file__),Path(delayed.__file__),E/'grid-long.json']
    return dict(release=False,hardware_verified=False,contact=off,added_screen=on,table=table,
        rejected=negative(folder),missing=missing,samples=sum(z['samples'] for z in [*off.values(),*on.values()]),
        hashes={f.name:sha(f) for f in files},
        scope='Change one factor at a time. The 20 ms reference at zero offset is reused. No combined arbitrary phase and delay coverage, power, component or release approval.')


if __name__=='__main__':
    assert __debug__ and sys.argv[2] in ('--available','--write','--check')
    v=report(Path(sys.argv[1]),sys.argv[2]!='--available')
    print(len(v['contact']),len(v['added_screen']),v['samples'],v['rejected'])
    if sys.argv[2]=='--available':print(v['missing'])
    else:
        target=E/'grid-contact.json'
        raw=json.dumps(v,allow_nan=False,indent=1)+'\n'
        if sys.argv[2]=='--write':target.write_text(raw)
        assert target.read_text()==raw
