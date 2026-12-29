"""Export one row per physical item and path. Separate operating estimates from stress tests."""
from pathlib import Path
import csv
import io
import math
import json
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'heat'))
from positions import positions,sha,read,E
from contributions import circuit_index


def number(v):
    if isinstance(v,float):
        assert math.isfinite(v)
        return format(v,'.11g')
    # Keep literal part values and net labels intact in spreadsheet readers.
    if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')):return "'"+v
    return v


def write(name,rows):
    assert len(rows) and all(list(d)==list(rows[0]) for d in rows),name
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,list(rows[0]))
    w.writeheader()
    for q in rows:w.writerow({k:number(v) for k,v in q.items()})
    p=E/('heat-'+name+'.csv')
    p.write_text(buf.getvalue(),encoding='utf-8-sig',newline='')
    with p.open(encoding='utf-8-sig',newline='') as f:
        saved=list(csv.DictReader(f))
    assert len(saved)==len(rows)
    for a,b in zip(saved,rows,strict=True):
        assert all(a[k]==('' if v is None else str(number(v))) for k,v in b.items())
    return dict(file=p.name,sha=sha(p),rows=len(saved))


def index(q):
    return q['input']['index']


def parts(inputs,base,reference,weak,small,stress):
    groups,mapping=circuit_index()
    assert set(mapping)==set(base['parts'])==set(reference['land'])==set(weak['land'])
    rows=[]
    for r,k in sorted(mapping.items(),key=lambda item:(item[1],item[0])):
        g=groups[k]
        tag=g['board']
        record=inputs[tag+'/'+r]
        z=base['parts'][r]
        alt=stress.get(r,{})
        assert bool(alt)==(z['type']=='open')
        s=reference['land'][r]
        t=weak['land'][r]
        assert z['W'] is None or s['max_input_W']>=z['W']-1.e-9
        assert s['max_land_C']>=base['land_C'][r]['mean_C']-2.e-4
        assert s['board']==tag==t['board'] and s['max_input_W']==t['max_input_W']
        a=base['land_C'][r]
        b=small['land_C'][r]
        rows.append(dict(board=tag,page=g['sheet'],section=g['title'],part=r,mpn=record['mpn'],value=record['value'],
             operating_basis=z['type'],reference_case=index(base),reference_W=z['W'],reference_current_A=z['A'],
             pad_mean_C=a['mean_C'],pad_peak_C=a['peak_C'],fine_pad_mean_C=b['mean_C'],fine_pad_peak_C=b['peak_C'],
             fine_minus_reference_mean_K=b['mean_C']-a['mean_C'],highest_input_W=s['max_input_W'],input_case=s['power_case'],
             highest_mean_pad_C=s['max_land_C'],pad_case=s['temperature_case'],restricted_mean_pad_max_C=t['max_land_C'],
             restricted_case=t['temperature_case'],test_only=alt.get('kind'),separate_test_W=alt.get('W'),
             separate_test_rise_K=alt.get('own_rise_K'),basis=z['note']))
    assert abs(sum(q['reference_W'] or 0 for q in rows)-base['totals']['part_W'])<1.e-7
    return rows


def points(base,reference):
    rows=[]
    for tag,v in base['paths'].items():
        for key,item in v.items():
            top=reference['copper'][tag+'/'+key]
            if item['W'] is not None:assert top['W']>=item['W']-1.e-9
            rows.append(dict(board=tag,path=key,reference_case=index(base),mode=item['mode'],
                 current_A=item['A'],loss_W=item['W'],barrels_W=item['hole_W'],highest_loss_W=top['W'],
                 highest_case=top['index'],allocated=item['allocated'],probe_source=item['probe_source'],
                 probe_sink=item['probe_sink'],probe_A=item['probe_A'],probe_mohm=item['probe_mohm'],probe_W=item['probe_W'],
                 probe_step_mm=item['probe_grid_mm'],sinks_A=json.dumps(item['path']['sinks_A'],sort_keys=True)))
    assert len(rows)==264 and sum(z['allocated'] for z in rows)==61
    assert abs(sum(z['loss_W'] or 0 for z in rows)-base['totals']['copper_W'])<1.e-8
    return rows


def sweep(base,weak):
    rows=[]
    for n,(a,b) in enumerate(zip(base['cases'],weak['cases'],strict=True)):
        assert a['index']==b['index']==n
        for field in ('fixture','rectifier','mode','line_V','part_W','copper_W'):
            assert a[field]==b[field],(n,field)
        row=dict(case=n,line_V=a['line_V'],auxiliary_mode=a['mode'],output_W=a['output_W'],
              parts_W=a['part_W'],copper_W=a['copper_W'],total_W=a['part_W']+a['copper_W'])
        for name,d in (('ref_',a),('restricted_',b)):
            row.update({name+'board_peak_C':d['max_board_C'],name+'pad_mean_max_C':d['max_pad_C'],
                name+'hot_pad':d['hot_pad'],**{name+k+'_junction_C':v for k,v in d['j_C'].items()},
                **{name+k+'_sink_C':v for k,v in d['sink_C'].items()}})
        rows.append({**row,'amplifier_fixture':a['fixture'],'bridge_fixture':a['rectifier']})
    assert len(rows)==464 and len(set(q['bridge_fixture'] for q in rows))==336
    return rows


def external(data):
    rows=[]
    for profile,x in data.items():
        for k,device in x['external'].items():
            rows.append(dict(profile=profile,case=index(x),line_V=x['input']['line_V'],load=k,
                   method=device['type'],W=device['W'],description=device['note'],
                   inputs=json.dumps(device.get('inputs',{}),sort_keys=True,ensure_ascii=False)))
    return rows


def generate():
    sources={Path(__file__).name:sha(Path(__file__)),'b1-positions.csv':sha(E/'b1-positions.csv')}
    def checked(stem):
        p=E/(stem+'.json')
        v=read(p)
        assert not v['release'] and not v['hardware_verified']
        sources[p.name]=sha(p)
        return v
    cases={k:checked('thermal-target-1-'+k) for k in ('272','325','102','453','272-clean-64',
                   '272-quiet-64','272-half-64','325-drive-64')}
    norm=checked('thermal-envelope-target-1')
    warm=checked('thermal-envelope-shielded-1')
    small=checked('thermal-target-0.5-272')
    stress=checked('sensitivity')['positions']
    ref=parts(positions(),cases['272'],norm,warm,small,stress)
    wire=points(cases['272'],norm)
    groups={'locations':ref,'paths':wire,'loads':sweep(norm,warm),'external':external(cases)}
    results={k:write(k,v) for k,v in groups.items()}
    print('survey.py',{k:d['rows'] for k,d in results.items()},flush=True)
    out=dict(inputs=sources,outputs=results,path_estimates=sum(r['loss_W'] is not None for r in wire),
        operating_estimates=sum(r['reference_W'] is not None for r in ref),
        comparison_cases=sum(r['test_only'] is not None for r in ref),release=False,hardware_verified=False,
        scope='One row per item at 70 deg C air. Blank means unavailable. A zero is the value in the stated model. Do not add independent maxima, external equivalents, or supplemental trials to the baseline.')
    (E/'heat-survey.json').write_text(json.dumps(out,allow_nan=False,indent=1)+'\n')


if __name__=='__main__':generate()
