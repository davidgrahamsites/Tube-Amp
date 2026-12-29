"""Compare independent bias-source requests with the same preamp and primary delays."""
from copy import deepcopy
from itertools import product
from pathlib import Path
import json
import sys
import joint_trip as j
from joint_trip import source,scr,ramp,E,read,sha
from source_observer import phase_bounds
from rating_windows import close

def levels(record,when,end):
    obs=record['observed']
    close(obs['last_s'],end)
    close(obs['opening_s'],when+.020)
    assert obs['samples']>20000 and obs['initial_error_V']<.01
    assert obs['primary_end_Arms']<1.e-4 and obs['B_end_V']>0
    assert obs['commands_s']['B']==when
    cutoff=record['cutoff']
    assert cutoff['body_present'] and cutoff['quality']=='accepted'
    close(cutoff['off_time_s'],when+.00015)
    assert 0.<=cutoff['max_equation_error_A']<.0001 and record['peak_reverse_A']>=0.
    assert record['reference_diff_V'][0]<=record['reference_diff_V'][1]
    for s,amp in [('a',20.),('b',0.)]:
        a=obs['sockets'][s]
        close(a['command']['time_s'],when)
        close(a['command']['injection_uA'],amp)
        close(a['opening']['time_s'],when+.020)
        assert max(map(abs,a['deviation'].values()))<2.e-5
        assert .8<=a['peak']['time_s']<=end
        assert (a['above25']['seconds']>0.)==(a['peak']['plate_W']>25.)
        assert 0.<=a['above25']['seconds']<=end-.8
        for name in ('plate100_W','screen100_W','cathode100_A'):
            z=a[name]
            assert z['mean']>0. and z['width_s']==.1 and .8<=z['end_s']<=end
    aa,bb=[obs['sockets'][k] for k in 'ab']
    def both(fn):return max(fn(v) for v in (aa,bb))
    return dict(end_s=end,command_s=when,delay_ms=1000*(when-.8),samples=obs['samples'],
        source_V=aa['command']['JP027_1_V'],plate_at_request_W=aa['command']['plate_W'],
        plate_W=aa['plate100_W']['mean'],v6_W=bb['plate100_W']['mean'],
        mean_end_ms=1000*(aa['plate100_W']['end_s']-when),peak_W=aa['peak']['plate_W'],
        peak_after_ms=1000*(aa['peak']['time_s']-when),screen_W=both(lambda a:a['screen100_W']['mean']),
        shunt_A=both(lambda a:a['peak_shunt_A']),above_25_ms=1000*aa['above25']['seconds'],
        excess_J=aa['above25']['excess'],storage_V=obs['B_end_V'],cutoff_peak_W=cutoff['switch_peak_W'],
        reverse_peak_A=record['peak_reverse_A'])


def discharge(d,when,timing,values):
    if timing=='off':
        assert d is None
        return
    delay,r1,r2,drop=scr.TIMES[timing]
    close(d['start_s'],when+delay)
    close(d['end_s'],values['end_s'])
    close(d['bank_end_V'],values['storage_V'])
    assert d['reference_V']==drop and d['model_current_difference_A']<.002
    assert d['minimum_scr_A']<=d['maximum_scr_A'] and d['maximum_scr_A']>.04
    assert (d['minimum_scr_A']<.005)==(d['first_below_5mA_s'] is not None)
    for k in ('signed_J','maximum_W','minimum_W'):
        close(d['dump_1'][k]/r1,d['dump_2'][k]/r2)
    for k in ('dump_1','dump_2','scr','pass_element'):
        q=d[k]
        assert q['maximum_W']>0 and q['minimum_W']<=q['maximum_W']
        assert q['signed_J']<=q['maximum_W']*(d['end_s']-d['start_s'])+1.e-8
    g=d['edge']
    assert g['ramp_us']==1. and g['samples']>=99 and g['peak_pair_error_A']<1.e-5
    assert g['peak_device_error_A']<1.e-4 and min(g['first_resistor_J'],g['second_resistor_J'],g['device_J'])>0
    values.update(min_scr_A=d['minimum_scr_A'],max_scr_A=d['maximum_scr_A'],
      dump_B_W=max(d['dump_2']['maximum_W'],g['peak_resistor_2_W']),
      dump_B_J=d['dump_2']['signed_J']+g['second_resistor_J'],pass_W=d['pass_element']['maximum_W'],
      pass_J=d['pass_element']['signed_J'],dump_end_V=d['bank_end_V'],scr_J=d['scr']['signed_J']+g['device_J'])


def validate(q,meta,src,initial):
    assert all(q[k]==v for k,v in meta.items())
    assert q['prior']['possible_with_cap_error'] and 35<=q['prior']['hold_cap']['min_V']<=35.007
    assert 0<len(q['attempts'])<=4
    when=initial
    for a in q['attempts']:
        close(a['guess_s'],when)
        deck=j.combined(src,when,q['tag'],q['timing'])
        assert source.bias.fixture_hash(deck)==a['fixture']
        when=a['observed_s']
    bounds=phase_bounds(q['phases'])
    close(a['guess_s'],when)
    close(when,bounds['B'])
    z=q['comparison']
    assert z['observed']['commands_s']==bounds and a['samples']==z['observed']['samples']
    values=levels(z,when,when+j.WINDOW)
    discharge(z['dump'],when,q['timing'],values)
    values.update(line_V=meta['line_V'],fault=q['fault'],timing=q['timing'],step_us=q['step_us'],
        tag=q['tag'],first_ms=(bounds['A']-.8)*1000,fixture=a['fixture'],reserve_V=q['prior']['hold_cap']['min_V'])
    return values


def bad_cases(folder):
    spec='132:diode:fast:35'
    src,_,_,initial,meta=j.base(folder,*j.parts(spec))
    ref=read(j.output(spec))
    tests=[(('release',),True),(('hardware_verified',),True),(('window_s',),.10),
          (('allocation_uA',),[2,2,16]),(('prior','hold_cap','min_V'),34.9),
          (('attempts',0,'fixture'),'invalid'),(('phases',2,'offset_s'),.001),
          (('phases',0,'details','B','previous_V'),0.),(('phases',1,'details','A','prior_sample'),0),
          (('comparison','cutoff','off_time_s'),.9),(('comparison','dump','edge','peak_pair_error_A'),.001),
          (('comparison','dump','dump_2','signed_J'),0.),(('comparison','observed','opening_s'),.9),
          (('comparison','observed','sockets','b','command','injection_uA'),20.)]
    for keys,value in tests:
        q=deepcopy(ref)
        leaf=q
        for k in keys[:-1]:leaf=leaf[k]
        assert leaf[keys[-1]]!=value
        leaf[keys[-1]]=value
        try:validate(q,meta,src,initial)
        except AssertionError:continue
        raise AssertionError(keys)
    return len(tests)


def report(folder,complete=True):
    rows={}
    for spec in j.TRIALS+j.EXTRA:
        file=j.output(spec)
        if not file.exists():
            assert not complete,spec
            continue
        src,_,_,initial,meta=j.base(folder,*j.parts(spec))
        row=validate(read(file),meta,src,initial)
        row.update(file=file.name,sha256=sha(file))
        rows[spec]=row
    groups=[]
    for line,tag in product((132,242),source.FAULTS):
        keys=[f'{line}:{tag}:{k}' for k in ['off:35','fast:35','slow:35','fast:17.5']]
        if not all(k in rows for k in keys):continue
        off,fast,slow,fine=[rows[k] for k in keys]
        for row in [fast,slow]:
            close(row['command_s'],off['command_s'])
            assert abs(row['source_V']-off['source_V'])<.001
            assert abs(row['plate_at_request_W']-off['plate_at_request_W'])<.01
        assert fast['fixture']==fine['fixture'] or fast['command_s']!=fine['command_s']
        groups.append(dict(line_V=line,tag=tag,fault=off['fault'],cases=keys,
            fast_change_W=fast['plate_W']-off['plate_W'],slow_change_W=slow['plate_W']-off['plate_W'],
            step_change_W=fine['plate_W']-fast['plate_W'],step_peak_W=fine['peak_W']-fast['peak_W'],
            step_dump_J=fine['dump_B_J']-fast['dump_B_J'],step_delay_ms=fine['delay_ms']-fast['delay_ms']))
    if complete:assert len(rows)==24 and len(groups)==6
    deps=[Path(__file__),Path(j.__file__),Path(__file__).with_name('source_observer.py')]
    return dict(hardware_verified=False,release=False,rows=rows,groups=groups,
        controls=bad_cases(folder),samples=sum(z['samples'] for z in rows.values()),
        hashes={f.name:sha(f) for f in deps},
        scope='One additional bias comparison, 20 ms primary opening, 150 us preamp cutoff, three screen choices. Stop each comparison 180 ms after its own request. No hardware qualification or late interval inference.')


if __name__=='__main__':
    assert __debug__ and sys.argv[2] in ('--available','--write','--check')
    q=report(Path(sys.argv[1]),sys.argv[2]!='--available')
    print(len(q['rows']),len(q['groups']),q['samples'],q['controls'])
    for k,v in q['rows'].items():print(k,v['delay_ms'],v['plate_W'],v['peak_W'])
    if sys.argv[2]!='--available':
        path=E/'grid-joint.json'
        raw=json.dumps(q,indent=1,allow_nan=False)+'\n'
        if sys.argv[2]=='--write':path.write_text(raw)
        assert path.read_text()==raw
