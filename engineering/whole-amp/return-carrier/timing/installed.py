"""Collect the board-specific calibration and level records. Keep switched and averaged checks separate."""
from contextlib import nullcontext
from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'revision-e/analysis'))
import pilot_e as e
from pilot_e import pd,d,sha,read,common
import pulse_report
TRIALS={'half-all':('heavier','lighter'),'catalog-drawn':('masked','bare')}
FLAGS={'hardware_verified':False,'operation_authorized':False,'release':False}


def expected(letter):
    tests={}
    for label,models in TRIALS.items():
        for member,model in enumerate(models,1):
            tests[f'{label}-{member}-hold']=(label,model,member,0)
            tests[f'{label}-{member}-pulse']=(label,model,member,10)
    if letter=='D':tests['half-all-1-refined']=('half-all','heavier',1,5)
    return tests


def evidence(letter):
    assert letter in ('D','E')
    return HERE.parent/f'revision-{letter.lower()}/analysis/evidence'


def filename(work,entry,tag):
    label,model,member,step=entry
    folder=work/('t05-'+tag.lower())/label
    if step:
        return folder/'board-pulses'/f'result-{label}-{model}-{member}-{376 if member==1 else 424}-{step}.json'
    return folder/'t05-common'/f'{model}-{member}-20000-600-720.json'


def capture(work,letter,entry):
    label,model,member,step=entry
    path=filename(work,entry,letter)
    with (e.use_e() if letter=='E' else nullcontext()),pd.selection(work,label) as (folder,basis):
        assert path.parents[1]==folder
        if step:
            key=f'{label}:{model}:{member}:{376 if member==1 else 424}:{step}'
            data=pulse_report.result(folder,key)
            item=read(path)['reference']
            assert data['edge_ns']==4 and data['result_sha']==sha(path)
            method='open-loop PWM'
        else:
            common.run(folder,basis,f'{model}:{member}:20000:600:720',True)
            item=read(path)
            data=item['result'].copy()
            assert data['checked_cycles']==703
            data['worst_error_W']=max(abs(v['error_W'])for v in data.pop('loads'))
            method='averaged bridge'
    assert all(item[k]==v for k,v in FLAGS.items()) and item['pcb']['strategy']=='T05-'+letter
    assert item['pcb']['setting']==label
    fit=item['fit']
    if letter=='E':
        doc=read(evidence('E')/'normal-bias.json')
        row,=[q for q in doc['checks']if q['setting']==label and q['member']==member]
        assert row['fixture']==fit['transient'] and row['trim_ohm']==fit['trim_ohm']
        assert row['model']==model and not doc['transition_covered']
    sources={p.name:sha(p)for p in (Path(__file__),Path(pulse_report.__file__),d.TABLE,Path(pd.__file__),Path(common.__file__),
        evidence(letter).parents[1]/'board/T05_Return.kicad_pcb',evidence(letter).parents[1]/'evidence/seal.json')}
    if letter=='E':
        sources.update({p.name:sha(p)for p in [Path(e.__file__),e.WINDOW,evidence('E')/'normal-bias.json']})
    return dict(board='T05-'+letter,method=method,sources=sources,setting=label,model=model,member=member,step_ns=step,
        signal_hz=20000,cache_record_sha=sha(path),fit=fit,pcb=item['pcb'],data=data,**FLAGS)


def collect(work,letter):
    root=evidence(letter)
    cases=expected(letter)
    rows={}
    for name,case in cases.items():
        file=root/('drive-'+name+'.json')
        rec=read(file)
        assert rec['cache_record_sha']==sha(filename(work,case,letter))
        assert rec['sources'][Path(__file__).name]==sha(Path(__file__))
        assert rec['board']=='T05-'+letter and all(rec[k]==v for k,v in FLAGS.items())
        assert (rec['setting'],rec['model'],rec['member'],rec['step_ns'])==case
        rows[name]=rec
    paired=[]
    for tag,models in TRIALS.items():
        for i,model in enumerate(models,1):
            a,b=(rows[f'{tag}-{i}-{kind}']for kind in ('hold','pulse'))
            assert a['fit']==b['fit'] and a['pcb']==b['pcb']
            levels=a['data']['levels']
            p=b['data']
            assert levels[0]['cycle']==18 and levels[-1]['cycle']==720
            lo,hi=p['limits_Vpk']
            assert [lo,hi]==a['data']['limits_V']
            first=a['data']['minimum']
            pwm=p['switching']
            paired.append(dict(setting=tag,model=model,case=i,trim_ohm=a['fit']['trim_ohm'],banks_pF=p['banks_pF'],
                khz=p['khz'],average_cycle18_V=levels[0]['peak_V'],average_cycle720_V=levels[-1]['peak_V'],
                average_margin_mV=first['margin_V']*1000,average_worst=first['cycle'],
                switched_cycle18_V=pwm['levels_Vpk'][-1],switched_margin_mV=pwm['worst_V']*1000,switched_worst=pwm['cycle'],
                early_change_mV=p['level_change_V']*1000))
    assert all(pair[0]['banks_pF']==pair[1]['banks_pF']for pair in (paired[:2],paired[2:]))
    records={name:sha(root/('drive-'+name+'.json'))for name in rows}
    return dict(board='T05-'+letter,evidence=records,comparisons=paired,checked_averaged_cycles=4*703,
        checked_switched_cycles=5*(len(records)-4),continuous_switching_validated=False,**FLAGS)


def issue(path,doc,check):
    result=json.dumps(doc,indent=1,allow_nan=False)+'\n'
    if not check:path.write_text(result)
    assert path.read_text()==result
    print('installed.py',path.name,'verified' if check else 'saved',flush=True)


if __name__=='__main__':
    assert __debug__
    work,letter=Path(sys.argv[1]),sys.argv[2]
    keys=[k for k in sys.argv[3:]if k!='--check']
    cases=expected(letter)
    if keys==['all']:keys=[*cases,'collect']
    assert keys and len(set(keys))==len(keys)
    for key in keys:
        if key=='collect':doc,file=collect(work,letter),'drive.json'
        else:doc,file=capture(work,letter,cases[key]),'drive-'+key+'.json'
        issue(evidence(letter)/file,doc,'--check'in sys.argv)
