"""Rebuild independent electrical comparisons and match every pad pair to the revised copper."""
from collections import Counter
from pathlib import Path
from math import pi,isclose
import sys,json
import numpy as np
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
OUTPUT=E/'inputs.json'
sys.path.insert(0,str(L/'can-performance'))
from discharge_response import heat,capture,fit,read,sha,ports
import sensitivity as legacy
BASE=L/'evidence'
SOURCE=BASE/'sensitivity.json'
EXTRA=('R244','R801','R802')
HOLD=dict(hardware_verified=False,operation_authorized=False,release=False)
TAG='325-drive-64'


def proof(work):
    old=read(SOURCE)
    assert not old['hardware_verified'] and not old['release']
    for k,v in old['inputs'].items():
        assert sha(Path(legacy.__file__)if k=='sensitivity.py'else BASE/k)==v,k
    test=old['positions']
    report,s,origin,trace=capture(work,'target',.5,TAG)
    first=work/'discharge'/f'review-wide-target-0.5-{TAG}-nominal.json'
    boards=read(first)['boards']
    assert set(test)=={k for k,v in s.lands.items() if v['type']=='open' and v['W'] is None}
    assert set(test).isdisjoint(EXTRA) and set(EXTRA)<=set(report['land_C'])
    assert s.lands['R244']['W']==0.
    assert all(s.lands[k]['W']>=0 for k in ('R801','R802'))
    powers=fit.E/'power-geometry.json'
    geometries={'power':read(powers),'reverb':read(BASE/'reverb-geometry.json')}
    assert all(g['pcb_hash']==boards[b] for b,g in geometries.items())
    original={k:legacy.geometry(k)for k in geometries}
    assert Counter(v['board'] for v in test.values())=={'power':33,'reverb':20}
    return old,test,original,geometries,boards,{'earlier':sha(SOURCE),'power':sha(powers),'load':sha(first),
        'reference':sha(trace),'script':sha(Path(__file__))}


def groups(work):
    old,test,previous,layouts,boards,inputs=proof(work)
    index={}
    where={ref:v['board']for ref,v in test.items()}
    where.update({k:'power' for k in EXTRA})
    for ref,board in where.items():
        row=layouts[board]['parts'][ref]
        assert row['pads']==previous[board][ref]['pads'],ref
        pads=row['pads']
        assert len(pads)==2
        if ref in test:assert [p[1]for p in pads]==test[ref]['pads']
        index[ref]=dict(board=board,origin=row['origin'],pads=pads,source=test[ref]['kind']if ref in test else 'feed',
            mpn=test[ref]['mpn']if ref in test else None)
    assert len(index)==56 and Counter(v['source']for v in index.values())==dict(ripple=38,bridge=5,park=3,edge=5,wet=2,feed=3)
    labels=[]
    def trial(name,mode,watts,**info):
        assert set(watts)<=set(index) and len(watts)>0 and min(watts.values())>=0
        labels.append(dict(name=name,kind=mode,watts=watts,total_W=sum(watts.values()),**info))
    for row in old['ac']:
        watts={}
        for ref,item in test.items():
            if item['kind']!='ripple':continue
            q=item['rows'][row['row']]
            assert q['f_Hz']==row['f_Hz']and q['V_rms']==.01
            r=q['ESR_ohm']
            current=.01/abs(r+item['feed_ohm']+1/(2j*pi*q['f_Hz']*item['cap_F']))
            assert isclose(q['A_rms'],current,rel_tol=1.e-11)
            watts[ref]=current**2*r
            if ref=='C240':watts['R244']=current**2*976
        assert len(watts)==39 and watts.keys()==row['by_ref_W'].keys()
        assert all(isclose(v,row['by_ref_W'][k],rel_tol=1.e-11)for k,v in watts.items())
        trial('ripple-'+str(row['row']),'ripple',watts,hz=row['f_Hz'],volts_rms=.01,earlier_K=row['max_pad_rise_K'])
    raw=read(BASE/'bypass-ripple.json')
    for i,row in enumerate(raw['rows']):
        w=row['extra_W']
        assert set(w)==legacy.FIXED|{'R801','R802'} and isclose(sum(w.values()),row['total_W'],rel_tol=1.e-10)
        for v in row['branches'].values():
            for ref,unit in v['parts'].items():
                assert isclose(w[ref],unit['ohm']*unit['current_A']**2,rel_tol=1.e-9)
        assert isclose(w['R801'],w['R802'],rel_tol=1.e-11)
        trial('rail-'+str(i),'bridge',w,source_case=row['index'],line_V=row['line_V'],film_ohm=row['film_ohm'],can_ohm=row['can_ohm'])
    for k,row in sorted(test.items()):
        kind=row['kind']
        if kind in ('ripple','bridge'):continue
        if kind=='edge':w=row['cap_F']*row['trial_step_V']**2*row['cycles_s']
        elif kind=='park':w=row['trial_V']**2/row['ohm']
        elif kind=='wet':
            a=row['inputs']
            w=(2*pi*a['f_Hz']*a['cap_F']*a['terminal_rms_V'])**2*a['series_ohm']
        else:raise ValueError(kind)
        assert isclose(w,row['W'],rel_tol=1.e-11)
        trial(k,kind,{k:w})
    assert len(labels)==38 and set().union(*(v['watts']for v in labels))==set(index)
    assert len(set(v['name']for v in labels))==len(labels)
    return dict(inputs=inputs,boards=boards,reference_case=TAG,ports=index,trials=labels,
        nominal_example_W={k:v['W']for k,v in test.items()},simultaneous_operation=False,**HOLD)


if __name__=='__main__':
    assert __debug__
    result=groups(Path(sys.argv[1]))
    text=json.dumps(result,allow_nan=False,separators=(',',':'))+'\n'
    if '--check' not in sys.argv:OUTPUT.write_text(text)
    assert OUTPUT.read_text()==text
    print('sources_open.py',len(result['ports']),len(result['trials']),Counter(v['kind']for v in result['trials']))
