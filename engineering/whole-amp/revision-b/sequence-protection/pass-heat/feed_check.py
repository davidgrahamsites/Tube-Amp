"""Compare the stored 132 V starts with two 198 kOhm feeds. Never run the circuit."""
from pathlib import Path
import sys,json
import review,limits
from review import PROGRAM,STAGES,WHOLE,sha,HERE
FEED=HERE.parent/'feed'
F=FEED/'evidence'
OUT=HERE/'evidence/feed-heat.json'
FLAGS=dict(issued_change=False,release=False,hardware_verified=False,operation_authorized=False)
def read(p):return json.loads(p.read_bytes())


def item(tag,control,case):
    root=read(control)
    test=read(case)
    assert root['original']==test['original']and root['reference']==test['reference']
    assert root['tag']==test['tag']==tag and root['inputs']==test['inputs']
    assert test['actual']['net_sha256']==test['candidate']!=root['candidate']
    assert test['bias_feed_ohm']==[198000,198000]and test['additional_load']is False
    assert all(test[k]==v for k,v in FLAGS.items())
    files=[F/'screen.json',F/'stock.json',FEED/'feed_fixture.py',FEED/'circuit.py',
           FEED/'cold.py',PROGRAM/'first_ms.py',control]
    assert {p.name:sha(p)for p in files}==test['bias_source']
    old=review.record(tag,control)['actual']
    a=test['actual']
    assert a['case']==root['actual']['case'] and a['case']['line']==132 and test['samples']>0
    assert a['max_port_KCL_A']<2.e-6
    assert a['limits_met']==(a['first_40V_s']is None and a['first_20V_gate_s']is None)
    update=limits.screen(a)
    comparison=old['decision']==update['decision']=='hold'and old['window_s']==update['window_s']
    shifts=None
    if comparison:
        shifts={k:v['energy_J']-old['devices'][k]['energy_J']for k,v in update['devices'].items()}
    return dict(feed=update,previous=old,case=a['case'],prior=root['candidate'],fixture=test['candidate'],
                matched_energy_delta_J=shifts,pre_end_V=a.get('pre_end_V'),high_delta_A=test['over_13V_A'],
                regulator_drop_at_peak_A_V=test['drop_at_peak_A_V'],samples=test['samples'])


def records(verify):
    old=read(review.DEST)
    assert old==json.loads(json.dumps(review.evaluate(),allow_nan=False))
    static=read(F/'screen.json')
    assert static['total']==6000 and static['steady_comparisons_clear']
    files=[Path(__file__),Path(review.__file__),Path(limits.__file__),review.DEST,
           FEED/'cold.py',FEED/'circuit.py',FEED/'feed_fixture.py',F/'screen.json',F/'stock.json']
    results={}
    for name in STAGES:
        p='start-'+name+'.json'
        control,case=PROGRAM/'evidence'/p,F/p
        results[name]=item(name,control,case)
        assert results[name]['previous']==old['cases'][name]['actual']
        files.extend([control,case])
    obj=dict(sources={str(p.relative_to(WHOLE)):sha(p)for p in files},cases=results,
         previous_feed_ohm=149700,revised_feed_ohm=198000,base_series_ohm=232,
         programming_ohm=48890,thermal_qualification=False,winding_protection_verified=False,**FLAGS)
    data=json.dumps(obj,indent=1,allow_nan=False,sort_keys=True)+'\n'
    if not verify:OUT.write_text(data)
    assert OUT.read_text()==data
    for k,d in results.items():
        a=d['feed']
        print('feed_check.py',k,a['decision'],a['window_s'],a['devices']['regulator']['peak_abs_V'],
               a['devices']['first']['energy_J'],a['devices']['cutoff']['peak_W'])


if __name__=='__main__':
    assert __debug__
    records('--check'in sys.argv)
