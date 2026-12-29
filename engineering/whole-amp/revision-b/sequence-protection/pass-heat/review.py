"""Read the four paired cold records and preserve their model identities."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import limits

HERE=Path(__file__).resolve().parent
PROGRAM=HERE.parent/'program'
POWER=HERE.parents[1]/'power'
WHOLE=HERE.parents[2]
STAGES=('abrupt','ramp','late','absent')
REF=(PROGRAM/'first_ms.py',PROGRAM/'divider.py',POWER/'preamp_switch.py',
     POWER/'startup.py',POWER/'models.py',WHOLE/'tools'/'check_preamp_start_stress.py',
     WHOLE/'tools'/'check_preamp_start_pass.py')
DEST=HERE/'evidence'/'stress.json'


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def record(tag,path):
    obj=json.loads(path.read_bytes())
    assert obj['tag']==tag and not any(obj[k]for k in
        ('issued_change','hardware_verified','release','operation_authorized'))
    assert all(sha(p)==obj['inputs'][p.name]for p in REF)
    assert obj['candidate']!=obj['reference']
    assert obj['original']['net_sha256']==obj['reference']
    assert obj['actual']['net_sha256']==obj['candidate']
    assert obj['original']['case']==obj['actual']['case']
    actual=obj['actual']
    assert actual['case']['line']==132
    assert actual['limits_met']==(tag!='abrupt')
    assert actual['max_port_KCL_A']<2.e-6
    assert obj['samples']>0
    prior=obj['original'].copy()
    if tag=='abrupt' and 'limits_met' not in prior:
        assert prior['voltage_screen_only'] is False and prior['first_40V_s']==prior['first_violation_s']
        prior['limits_met']=prior['voltage_screen_only']
    pair=dict(original=limits.screen(prior),actual=limits.screen(actual))
    new=pair['actual']
    old=pair['original']
    assert new['decision']==old['decision']
    delta={k:new['devices'][k]['energy_J']-old['devices'][k]['energy_J']
           for k in new['devices']}
    return dict(**pair,case=actual['case'],fixture=obj['candidate'],prior=obj['reference'],
        energy_delta_J=delta,regulator_A_above_13V=obj['over_13V_A'],
        peak_current_drop_V=obj['drop_at_peak_A_V'],samples=obj['samples'])


def evaluate():
    source=(PROGRAM/'first_ms.py').read_text()
    assert 'PWL(0 0 7 0 7.002 1)'in source
    assert '1e-12+V(cutcmd)^3/12.5'in (POWER/'preamp_switch.py').read_text()
    feeds={tag:PROGRAM/'evidence'/('start-'+tag+'.json')for tag in STAGES}
    files=(*REF,*feeds.values(),Path(limits.__file__),Path(__file__))
    stamps={str(f.relative_to(WHOLE)):sha(f)for f in files}
    groups={tag:record(tag,p)for tag,p in feeds.items()}
    assert all(sha(WHOLE/k)==v for k,v in stamps.items())
    return dict(sources=stamps,part_references=limits.SOURCE,cases=groups,
        start_s=limits.COMMAND_S,controlled_ramp_s=limits.RAMP_S,on_ohm=limits.FULL_ON_OHM,
        repeated_pulse_qualified=False,physical_cooling_verified=False,
        winding_protection_verified=False,release=False,operation_authorized=False,
        issued_change=False,hardware_verified=False)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Keep model checks enabled.')
    result=evaluate()
    body=json.dumps(result,sort_keys=True,allow_nan=False,indent=1)+'\n'
    if '--check'in sys.argv:
        assert DEST.read_text()==body
    else:
        DEST.write_text(body)
    for k,v in result['cases'].items():
        row=v['actual']
        print('review.py',k,row['decision'],row['window_s'],row['devices']['first']['energy_J'],
              row.get('screen',{}).get('cutoff',{}).get('comparison_peak_C'))
