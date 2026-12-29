"""Separate reference-board temperature rise from the actual loaded pad and regulator calculations."""
from pathlib import Path
from math import isclose
import csv
import re
from positions import E,read,sha,positions
from paths import dump

HERE=Path(__file__).resolve().parent
REFERENCE=HERE/'package-inputs.json'
MUTE=['junction','resistor','levels','levels_r']


def estimate(ref,row,model,air):
    w=row['max_input_W']
    r=model['K_W']
    thermal=model['kind']
    assert thermal in ('JA','JC','JT','network','event','Rth')
    limit=model['air_C']
    if thermal=='event':assert r is None and ref=='D343'
    if thermal=='network':assert ref in ('U4','U5','U6','U7')
    if thermal=='JC':assert ref in ('D201','D202','D203','D204')
    rise=w*r if r is not None and w is not None and thermal!='network' else None
    return dict(thermal_metric=thermal,thermal_K_W=r,reference_delta_K=rise,
        reference_JA_C=air+rise if rise is not None and thermal=='JA' else None,ambient_limit_C=limit,
        ambient_room_K=limit-air if limit is not None else None)


def build():
    sources=[Path(__file__),REFERENCE,E/'b1-positions.csv']
    def use(label):
        p=E/(label+'.json')
        sources.append(p)
        x=read(p)
        assert not x['release'] and not x['hardware_verified']
        return x
    source=read(REFERENCE)
    air=source['condition_C']
    models=source['models']
    a=use('thermal-envelope-target-1')
    b=use('thermal-envelope-shielded-1')
    assert air==a['temperature_C']==b['temperature_C']
    motion=use('thermal-target-1-fault-both')['events']
    rejected=set()
    mutes=[use('thermal-target_mute_'+name+'-1-272') for name in MUTE]
    parts={v['ref']:v for v in positions().values() if re.fullmatch('[UDQ][0-9]+',v['ref'])}
    assert len(parts)==61 and set(x['mpn'] for x in parts.values())==set(models)
    records={}
    for ref,item in parts.items():
        name=item['mpn']
        model=models[name]
        assert parts[model['ref']]['mpn']==name and model['url']
        row=a['land'][ref]
        alt=b['land'][ref]
        assert row['max_input_W']==alt['max_input_W'] and row['board']==item['board']
        best=estimate(ref,row,model,air)
        q=dict(ref=ref,mpn=name,board=item['board'],sheet=item['circuit'],
               peak_load_W=row['max_input_W'],load_index=row['power_case'],
               pad_mean_max_C=row['max_land_C'],restricted_pad_mean_max_C=alt['max_land_C'],**best)
        if ref in a['worst_junction_C_index']:
            q.update(target_junction_C=a['worst_junction_C_index'][ref][0],
                     restricted_junction_C=b['worst_junction_C_index'][ref][0])
        if ref in motion['coil']:q['independent_event_J']=motion['coil'][ref]['J']
        if ref=='U12':
            event=max(mutes,key=lambda m:m['parts'][ref]['W'])
            q['mute_peak_W']=event['parts'][ref]['W']
            q['mute_reference_C']=air+q['mute_peak_W']*model['K_W']
            q['mute_pad_mean_C']=event['land_C'][ref]['mean_C']
        if q['ambient_room_K'] is not None and q['ambient_room_K']<=0:rejected.add(ref)
        q.update(note=model['note'],reference=model['url'],part_detail=model['detail'])
        records[ref]=q
    assert rejected=={'U630'}
    assert isclose(records['U12']['mute_reference_C'],99.2681413,abs_tol=.001)
    assert not any(q['reference_JA_C'] is not None for q in records.values() if q['thermal_metric']!='JA')
    headers=list(dict.fromkeys(k for r in records.values() for k in r))
    f=E/'device-heat.csv'
    with f.open('w',encoding='utf-8-sig',newline='') as stream:
        dest=csv.DictWriter(stream,fieldnames=headers)
        dest.writeheader()
        dest.writerows(records.values())
    with f.open('r',encoding='utf-8-sig',newline='') as stream:
        assert {r['ref'] for r in csv.DictReader(stream)}==set(records)
    doc=dict(inputs={p.name:sha(p) for p in sources},rows=records,csv=sha(f),
        reference_air_C=air,zero_ambient_margin=sorted(rejected),release=False,hardware_verified=False,
        scope='Compare local air to ambient limits. Never add a reference-board rise to the modeled pad value. The JA column uses each manufacturer test board. JC and JT give a drop only. Network values use the heat sinks. Use the separate interrupted circuit for U12 and separate fault records for pulses. No production or installed temperature is inferred.')
    dump(E/'device-heat.json',doc)
    print('semiconductors.py',len(records),len(models),sorted(rejected),records['U12']['mute_reference_C'])


if __name__=='__main__':build()
