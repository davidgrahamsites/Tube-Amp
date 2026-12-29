"""Keep the common 180 ms comparison separate from every longer discharge attempt."""
from pathlib import Path
from copy import deepcopy
from itertools import product
import sys
import json
import screen_ramp as edge
from screen_ramp import actions,E,sha,read,scr
from pin_review import resources
from rating_windows import close

OFF=tuple((i,c,"off",s) for i,c,s in product((3,12),(30,34),(35.,17.5)))
ORIGINAL=((12,30,'fast',35.),(12,34,'fast',17.5),(12,34,'fast',35.),
          (12,34,'slow',35.),(12,34,'current',35.),(3,34,'fast',35.))
RAMP=((3,30,'fast',35.),(3,34,'fast',17.5),(12,34,'fast',17.5),
      (3,34,'fast',35.),(3,30,'fast',17.5),(3,34,'slow',35.),
      (3,34,'current',35.),(12,30,'fast',17.5),(12,34,'fast',35.))
LABEL={12:'R40 open',3:'C28 short'}


def name(kind,idx,cut,timing,us):
    return f"pin-{kind}-{idx}-{cut}-{timing}-{us:g}.json"


def recording(window,command,end,idx,cut,timing,kind):
    obs=window['observed']
    close(obs['last_s'],end)
    close(obs['opening_s'],command+actions.bias.DELAY)
    close(max(obs['commands_s'].values()),command)
    assert obs['initial_error_V']<.01 and obs['samples']>25000
    assert obs['primary_end_Arms']<1.e-4 and obs['B_end_V']>0
    cutoff=window['cutoff']
    close(cutoff['off_time_s'],command+.00015)
    assert cutoff['quality']=='accepted' and cutoff['body_present'] is True
    assert 0.<=cutoff['max_equation_error_A']<.0001
    assert window['reference_diff_V'][0]<=window['reference_diff_V'][1]
    assert window['peak_reverse_A']>=0.
    sockets=obs['sockets']
    for label,current in [('a',20.),('b',0.)]:
        a=sockets[label]
        close(a['command']['time_s'],command)
        close(a['command']['injection_uA'],current)
        close(a['opening']['time_s'],obs['opening_s'])
        assert a['command']['JP027_1_V']>=-cut-.25
        assert max(map(abs,a['deviation'].values()))<2.e-5
        assert actions.bias.FAULT<=a['peak']['time_s']<=end
        assert (a['above25']['seconds']>0)==(a['peak']['plate_W']>25.)
        assert 0<=a['above25']['seconds']<=end-actions.bias.FAULT
        for key in ('plate100_W','screen100_W','cathode100_A'):
            q=a[key]
            assert q['width_s']==.1 and q['mean']>0 and actions.bias.FAULT<=q['end_s']<=end
    a=sockets['a']
    def greatest(fn):return max(fn(z) for z in sockets.values())
    result=dict(plate_W=a['plate100_W']['mean'],other_W=sockets['b']['plate100_W']['mean'],
        peak_W=a['peak']['plate_W'],peak_from_command_ms=(a['peak']['time_s']-command)*1000.,
        peak_shunt_A=greatest(lambda s:s['peak_shunt_A']),highest_screen_W=greatest(lambda s:s['screen100_W']['mean']),
        excess_J=a['above25']['excess'],above_25_ms=1000*a['above25']['seconds'],
        command_W=a['command']['plate_W'],opening_W=a['opening']['plate_W'],
        storage_end_V=obs['B_end_V'],screen_end_V=cutoff['screen_end_V'],samples=obs['samples'],
        cutoff_error_A=cutoff['max_equation_error_A'],cutoff_peak_W=cutoff['switch_peak_W'],
        reverse_A=window['peak_reverse_A'],regulator_V=window['reference_diff_V'])
    d=window['dump']
    if timing=='off':
        assert d is None and kind=='action'
        return result
    delay,r1,r2,drop=scr.TIMES[timing]
    close(d['start_s'],command+delay)
    close(d['end_s'],end)
    close(d['bank_end_V'],obs['B_end_V'])
    assert d['reference_V']==drop and d['model_current_difference_A']<.002
    assert d['minimum_scr_A']<=d['maximum_scr_A'] and d['maximum_scr_A']>.04
    assert (d['minimum_scr_A']<.005)==(d['first_below_5mA_s'] is not None)
    for k in ('signed_J','maximum_W','minimum_W'):
        close(d['dump_1'][k]/r1,d['dump_2'][k]/r2)
    for k in ('dump_1','dump_2','scr','pass_element'):
        q=d[k]
        assert q['maximum_W']>0 and q['minimum_W']<=q['maximum_W']
        assert q['signed_J']<=q['maximum_W']*(end-d['start_s'])+1.e-8
    if kind=='ramp':
        z=d['edge']
        assert z['ramp_us']==1. and z['samples']>=99 and z['peak_pair_error_A']<1.e-5
        assert z['peak_device_error_A']<1.e-4
        assert z['first_resistor_J']>0 and z['second_resistor_J']>0 and z['device_J']>0
        result['edge']=z
    else:assert 'edge' not in d
    result.update(min_scr_A=d['minimum_scr_A'],max_scr_A=d['maximum_scr_A'],
                  first_below_5mA_s=d['first_below_5mA_s'],dump_A_J=d['dump_1']['signed_J'],
                  dump_B_J=d['dump_2']['signed_J'],dump_B_W=d['dump_2']['maximum_W'],
                  pass_W=d['pass_element']['maximum_W'],pass_J=d['pass_element']['signed_J'],
                  scr_J=d['scr']['signed_J'],screen_range_V=d['screen_monitor_V'])
    return result


def examine(q,kind,idx,cut,timing,step):
    assert q['hardware_verified'] is False and q['release'] is False
    assert q['line_V']==242 and q['fault']==LABEL[idx] and q['allocation_uA']==[20,0]
    assert (q['case_index'],q['cut_V'],q['timing'],q['step_us'])==(idx,cut,timing,step)
    assert q['prior']['possible_with_cap_error'] and 35<=q['prior']['hold_cap']['min_V']<=35.007
    att,=q['attempts']
    when=att['command_s']
    close(max(att['sensed'].values()),when)
    assert att['sensed']==q['comparison']['observed']['commands_s']
    assert att['stop_s']>=when+.18 and att['samples']>=q['comparison']['observed']['samples']
    assert q['complete']==(att['incomplete'] is None)==(q['full'] is not None)
    args=(idx,cut,timing,kind)
    data=recording(q['comparison'],when,when+.18,*args)
    if q['complete']:
        close(att['stop_s'],1.8)
        final=recording(q['full'],when,1.8,*args)
        assert final['samples']==att['samples']
    else:
        assert att['stop_s']<1.8 and 'Timestep too small' in att['incomplete']
        final=None
    return dict(fault=q['fault'],cut_V=cut,step_us=step,kind=kind,timing=timing,
        command_s=when,stop_s=att['stop_s'],deck=att['fixture'],before=att['command_s']-actions.bias.FAULT,
        comparison=data,complete=q['complete'],full=final)

def negatives():
    source=read(E/name('action',12,34,'fast',35))
    tests=[(('hardware_verified',),True),(('release',),True),(('allocation_uA',),[0,20]),
          (('attempts',0,'stop_s'),1.1),(('complete',),True),(('line_V',),235.4),
          (('step_us',),17.5),(('prior','hold_cap','min_V'),34.99),
          (('comparison','observed','last_s'),1.8),(('comparison','cutoff','max_equation_error_A'),.001),
          (('comparison','observed','sockets','a','command','injection_uA'),0.),
          (('comparison','observed','sockets','b','plate100_W','width_s'),.09),
          (('comparison','dump','dump_1','signed_J'),0.),
          (('comparison','dump','first_below_5mA_s'),1.1),
          (('comparison','dump','model_current_difference_A'),.1)]
    for keys,value in tests:
        q=deepcopy(source)
        z=q
        for k in keys[:-1]:z=z[k]
        assert z[keys[-1]]!=value
        z[keys[-1]]=value
        try:examine(q,'action',12,34,'fast',35.)
        except AssertionError:continue
        raise AssertionError(keys)
    return len(tests)


def load_all(folder,complete):
    rows=[]
    missing=[]
    known={}
    for kind,cases,prepare in [('action',OFF+ORIGINAL,actions.run),('ramp',RAMP,edge.run)]:
        for args in cases:
            file=E/name(kind,*args)
            if not file.exists():
                missing.append(file.name)
                continue
            q=read(file)
            resources(folder,q)
            r=examine(q,kind,*args)
            assert prepare(folder,*args,preview=True)==r['deck'],file.name
            r.update(file=file.name,sha256=sha(file))
            rows.append(r)
            known[file.name]=r
    pairs=[]
    for r in rows:
        if r['timing']=='off':continue
        key=next(i for i,f in LABEL.items() if f==r['fault'])
        baseline=name('action',key,r['cut_V'],'off',r['step_us'])
        if baseline not in known:continue
        b=known[baseline]
        close(r['command_s'],b['command_s'])
        z=r['comparison']
        v=b['comparison']
        assert abs(z['command_W']-v['command_W'])<.01
        pairs.append(dict(file=r['file'],control=baseline,
                   difference_W=z['plate_W']-v['plate_W'],peak_difference_W=z['peak_W']-v['peak_W'],
                   command_difference_W=z['command_W']-v['command_W']))
    if complete:
        assert not missing,missing
        assert len(rows)==23 and len(pairs)==15
    upstream=[E/'pin-dump-incomplete.json',E/'pin-dump-12-34-fast-35-failed.json']
    for file in upstream:
        q=read(file)
        assert q['release'] is False and q['hardware_verified'] is False
    failed=E/'pin-action-rejected.json'
    rejected=read(failed)
    resources(folder,rejected)
    assert not rejected['hardware_verified'] and not rejected['release']
    assert [(q['cut_V'],q['step_us']) for q in rejected['attempts']]==[(30,35.),(34,17.5)]
    for q in rejected['attempts']:
        assert q['exception']=='AssertionError' and q['test'] in Path(scr.__file__).read_text()
        assert q['deck']==actions.run(folder,3,q['cut_V'],'fast',q['step_us'],True)
    paths=upstream+[failed]+[Path(v.__file__) for v in (actions,scr,edge,actions.loss,actions.trip)]+[Path(__file__)]
    return dict(hardware_verified=False,release=False,rows=rows,missing=missing,pairs=pairs,
        controls=negatives(),rejected_cases=len(rejected['attempts']),complete_extensions=sum(r['complete'] for r in rows),
        observed_samples=sum(r['comparison']['samples'] for r in rows),
        hashes={p.name:sha(p) for p in paths},
        scope='At 242 V, apply the whole 20 uA to V5. Keep the preamp trip, reverse diode and primary command the same. The common interval ends 180 ms after the command. Retain 1.8 s records only when the later integration completed. The ramp family changes the transition law. No actual firing, latch, voltage rating, duty or physical restart is established.')


if __name__=='__main__':
    assert len(sys.argv)==3 and sys.argv[2] in ('--available','--write','--check')
    out=load_all(Path(sys.argv[1]),sys.argv[2]!='--available')
    print(len(out['rows']),len(out['pairs']),out['controls'],out['complete_extensions'])
    if sys.argv[2]!='--available':
        f=E/'grid-actions.json'
        raw=json.dumps(out,indent=1,allow_nan=False)+'\n'
        if sys.argv[2]=='--write':f.write_text(raw)
        assert f.read_text()==raw
