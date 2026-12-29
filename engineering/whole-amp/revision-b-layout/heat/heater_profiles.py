"""Apply the earlier warm heater ballast to each archived whole-amplifier operating point."""
from pathlib import Path
from itertools import product
import json
import re
import sys
from positions import E,R,W,read,sha,dump
import heater_link as h

HERE=Path(__file__).resolve().parent
PRIOR=W/'simulation/el34-heater-ballast.json'
ORIGINAL=W/'tools/check_el34_heater_ballast.py'
OUT=E/'heater-profiles.json'
FILE=re.compile(r'loss-(waves|drive|half|quiet|clean)-([0-9.]+)-(\d+)\.json')


def source(folder,row):
    """Match the source and current return on the exact warm netlist without retaining vendor text."""
    import profiles
    line=row['line_V']
    n=row['steps']
    mode=row.get('profile')
    if mode:deck,ref=profiles.make(folder,line,n,mode)
    else:deck,ref=profiles.w.circuit(folder,line,n)
    for k,v in ref.items():assert row[k]==v,(k,v)
    return ratios(deck,line,row['windows'][-1]['cards'])


def ratios(deck,line,cards):
    nominal=120 if line in (108,120,132) else 220
    ratio=6.782/nominal
    values={}
    for k,s in [('Rprimary','line core'),('Rh','s_h heater'),('Rheater','heater 0'),
                ('Eh','p_heat 0 core 0'),('Fh','core 0 Vh'),('Vh','p_heat s_h')]:
        found,=[r for r in deck.splitlines() if r.startswith(k+' ')]
        key,val=found.rsplit(' ',1)
        assert key==k+' '+s
        values[k]=float(val)
        if k in cards:
            assert cards[k]['nodes']==s.split() and float(cards[k]['value'])==values[k]
    assert values['Vh']==0 and values['Eh']==values['Fh'] and abs(values['Eh']-ratio)<1.e-14
    assert abs(values['Rheater']-h.equivalent(h.NOMINAL))<1.e-14
    return dict(tap_V=nominal,ratio=ratio,Rh_ohm=values['Rh'],Rprimary_ohm=values['Rprimary'],
                source_ohm=values['Rh']+values['Rprimary']*ratio**2)


def snapshot(t,params):
    c=t['cards']
    rs=params['source_ohm']
    load=c['Rheater']
    v=load['rms_V']
    vs=v*(1+rs/h.equivalent(h.NOMINAL))
    plain=h.measure(vs,rs,h.NOMINAL,0.,.22,0.)
    assert abs(v-plain['socket_V'])<1.e-10
    assert abs(plain['load_W']-load['mean_W'])<1.e-6
    assert abs(plain['current_A']-c['Rh']['rms_A'])<1.e-6
    assert abs(c['Rh']['mean_W']-plain['current_A']**2*params['Rh_ohm'])<1.e-6
    return dict(end_s=t['end_s'],source_V=vs,direct_V=v,raw_W=load['mean_W'],Rh_W=c['Rh']['mean_W'],
                split=h.branches(v,h.NOMINAL),original_current_A=load['rms_A'])


def evaluate(path,folder,existing=None):
    d=read(path)
    assert not d['hardware_verified'] and not d['release']
    assert d['reader_hash']==sha(HERE/'waveforms.py')
    if 'profile'in d:assert d['profile_hash']==sha(HERE/'profiles.py')
    assert d['reference_hash']==sha(R/'evidence'/d['reference'])
    assert len(d['windows'])==2
    if folder:
        params=source(folder,d)
    else:
        # Arithmetic replay. An exact netlist comparison requires the private model folder.
        assert existing is not None and existing['sha256']==sha(path)
        params=existing['winding']
        scale=6.782/(120 if d['line_V']<=132 else 220)
        c=d['windows'][-1]['cards']
        assert params['ratio']==scale and float(c['Rh']['value'])==params['Rh_ohm']
        assert params['source_ohm']==float(c['Rh']['value'])+float(c['Rprimary']['value'])*scale**2
    spans=[snapshot(t,params)for t in d['windows']]
    v=spans[-1]['source_V']
    rs=params['source_ohm']
    trials={key:h.extremes(v,rs,key)for key in ('common','separate')}
    samples=h.nominal(v,rs)
    for sample in samples.values():
        sample['Rh_W']=sample['current_A']**2*params['Rh_ohm']
        sample['changed_secondary_W']=sample['secondary_out_W']+sample['Rh_W']-spans[-1]['raw_W']-spans[-1]['Rh_W']
    return dict(path=path.name,sha256=sha(path),line_V=d['line_V'],steps=d['steps'],mode=d.get('profile','waves'),
                fixture=d['fixture'],winding=params,original=spans,nominal=samples,tests=trials,
                low_socket_wire_limit_ohm=h.low_wire_limit(v,rs))


def aggregate(rows,kind):
    limits={}
    for row in rows:
        for family,data in row['tests'][kind]['limits'].items():
            group=limits.setdefault(family,{})
            for name,q in data.items():
                direction=-1 if name.endswith('_min') else 1
                if name not in group or (q['value']-group[name]['value'])*direction>0:
                    group[name]=dict(**q,path=row['path'])
    return limits


def run(folder=None,verify=False):
    inputs=[Path(__file__),Path(h.__file__),PRIOR,ORIGINAL,HERE/'waveforms.py',HERE/'profiles.py']
    files=sorted(f for f in E.glob('loss-*.json')if FILE.fullmatch(f.name))
    assert len(files)>=15
    saved={r['path']:r for r in read(OUT)['rows']} if verify else {}
    old=read(PRIOR)
    assert old['checkpoint']=='CB-250' and old['voltage_target_V']==[h.LOW,h.HIGH]
    assert old['revised']['thresholds_winding_V']==[h.RELEASE,h.INSERT]
    assert [old['revised']['on_ohm_per_device']*n for n in [2,4]]==list(h.BYPASS)
    rows=[evaluate(f,folder,saved.get(f.name))for f in files]
    assert all(sha(E/r['path'])==r['sha256']for r in rows)
    limits={k:aggregate(rows,k) for k in ('common','separate')}
    for key,data in limits.items():
        values=data['allowed']
        print('heater_profiles.py',len(rows),key,[(field,round(values[field]['value'],6),values[field]['path'])
             for field in ('socket_V_min','socket_V_max','ballast_W_max','current_A_max')],flush=True)
    info=dict(inputs={f.name:sha(f)for f in inputs},rows=rows,summary=limits,source_range=h.TOL,
        nominal_loads_ohm=h.NOMINAL,socket_target_V=[h.LOW,h.HIGH],threshold_V=[h.RELEASE,h.INSERT],
        hardware_verified=False,release=False,
        method='Use the last warm 100 ms of each matching circuit. Hold other primary current waveforms fixed. Reflect the primary resistance to the 6.3 V winding. Replace the original heater load once. Sweep component endpoints and the continuous source interval including crossings. The common load trial scales every load. The separate trial varies V5 and V6 independently at their endpoints with the pilot and reference fixed. No cold filament, control delay, winding reactance or new primary thermal solution.')
    if verify:assert json.loads(json.dumps(info,allow_nan=False))==read(OUT)
    else:dump(OUT,info)


if __name__=='__main__':
    args=[x for x in sys.argv[1:]if x!='--check']
    assert args or '--check'in sys.argv
    run(Path(args[0])if args else None,'--check'in sys.argv)
