"""Pack the recorded review-board results for offline inspection. Keep numeric checks separate."""
from pathlib import Path
from itertools import product
import base64
import zlib
import json
import csv
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'heat'))
import review_heat as solver
import speaker_windows as speaker
import review_cases as plan
from review_heat import E,read,sha,hashes,pcb
from review_stack import POWER,WIDE

DATA=E/'review-fields.js'
LOADS={'102-quiet-64':'132 V quiet','102-half-64':'132 V half Clean','102':'132 V Clean',
       '102-drive-64':'132 V Drive','325-quiet-64':'220 V quiet','325-half-64':'220 V half Clean',
       '325-clean-64':'220 V Clean, coarse','325':'220 V Clean','325-drive-64':'220 V Drive',
       '325-drive-128':'220 V Drive, fine','453-quiet-64':'242 V quiet','453-half-64':'242 V half Clean',
       '453':'242 V Clean','453-drive-64':'242 V Drive'}
LOADS.update({'187':'108 V Clean','251':'120 V Clean','134':'198 V Clean',
        '315':'220 V Clean, hotter supply','379':'235.4 V Clean','443':'242 V Clean, hotter supply',
        '325-fine':'220 V Clean, fine','0-quiet-64':'132 V quiet, idle supply',
        '272-quiet-64':'220 V quiet, idle supply','400-quiet-64':'242 V quiet, idle supply'})
assert set(LOADS)==set(plan.TAGS)
LOADS={k:LOADS[k]for k in plan.TAGS}
BOARDS={'main':('Main',E/'main-wide-geometry.json',WIDE),
        'power':('Power and Control',E.parent/'clearance/evidence/power-geometry.json',POWER),
        'reverb':('Reverb',E/'reverb-geometry.json',pcb('reverb'))}
MODES=('target','shielded')
FACE=('front','back')


def layout():
    source=E/'b1-positions.csv'
    with source.open(encoding='utf-8-sig')as f:master={r['ref']:r for r in csv.DictReader(f)}
    data={}
    for tag,(name,geo,path)in BOARDS.items():
        entries=read(geo)
        assert sha(path)==entries['pcb_hash']
        parts={}
        for ref,row in entries['parts'].items():
            pins=[p[2:4]for p in row['pads']if p[0]]
            if not pins:continue
            if ref in solver.GROUP:
                value='200 kΩ'
                mpn='FMP200JR-52-200K'
            else:
                assert master[ref]['board']==tag
                value=master[ref]['value']
                mpn=master[ref]['mpn']
            parts[ref]=dict(box=row['box'],pins=pins,value=value,mpn=mpn)
        data[tag]=dict(name=name,parts=parts,openings=entries.get('edge_circles',[]),
                hash=entries['pcb_hash'],board=str(path.relative_to(E.parent)))
    assert sum(len(v['parts'])for v in data.values())==432
    return data


def encode(a,summary):
    assert a.ndim==2 and not np.any(np.isinf(a))and np.nanmin(a)>0 and np.nanmax(a)<650.
    bits=np.where(np.isnan(a),65535,np.rint(100*a)).astype('<u2')
    raw=base64.b64encode(zlib.compress(bits.tobytes(),6)).decode()
    b=np.frombuffer(zlib.decompress(base64.b64decode(raw)),dtype='<u2').reshape(a.shape)
    assert np.array_equal(np.isnan(a),b==65535)
    assert np.nanmax(abs(a-b.astype(float)/100))<=.00501
    assert abs(np.nanmax(a)-summary['peak_C'])<.0001
    return dict(w=a.shape[1],h=a.shape[0],raw=raw,peak=summary['peak_C'],xy=summary['xy_mm'])


def load(locations,source,mode,h,tag,trial,inputs,loads):
    f=E/f'review-wide-{mode}-{h:g}-{tag}-{trial}.json'
    d=read(f)
    r=d['result']
    assert not d['release']and not d['hardware_verified']
    assert d['boards']=={t:locations[t]['hash']for t in BOARDS}
    assert d['step_mm']==h and d['state']==trial and d['signal']==tag and d['mode']==mode
    assert abs(r['conservation_error_W'])<1.e-6 and r['max_residual_W']<1.e-8
    assert d['fields_hash']==sha(f.with_suffix('.npz'))
    for key,value in d['inputs'].items():
        if key not in source:source[key]=sha(E.parent.parent/key)
        assert source[key]==value,key
    a=inputs['records'][tag]
    assert a['circuit']==d['circuit'] and a['boards']==d['boards'] and a['bridge_input']==d['bridge_input']
    assert abs(a['device_W']-r['watts']['device'])<1.e-9 and set(a['parts'])==set(r['land_C'])
    assert abs(r['watts']['net_in']-a['device_W']-sum(r['local_W'].values()))<1.e-8
    match=speaker.match(loads,d['circuit'],tag)
    result=dict(speaker=match,file=f.name,receipt=sha(f),signal=tag,mode=mode,h=h,variant=trial,output=d['circuit']['output_W'],
        boards=r['board'],junctions=r['balance']['junction_C'],sinks=r['balance']['sinks_C'],
        body={k:v['body_C']for k,v in r['devices'].items()if k!='C141'},
        film=r['capacitor']['probe_C'],copper=r['local_W'],balance=r['conservation_error_W'],
        watts=r['watts']['net_in'])
    if h==.5 and trial=='nominal':
        assert set(r['land_C'])==set().union(*(set(q['parts'])for q in locations.values()))
        result.update(lands=r['land_C'],flows=r['heat_flow'])
        with np.load(f.with_suffix('.npz'),allow_pickle=False)as archive:
            result['fields']={t:{k:encode(archive[t+'_'+k],r['board'][t][k])for k in FACE}for t in BOARDS}
        for t in BOARDS:
            q=result['flows'][t]
            assert q['tile_mm']==8 and len(q['rows'])==q['h']*q['w']
            assert q['tile_balance_error_W']<1.e-8
            assert q['columns']==['east_mean_W','south_mean_W','net_out_W','east_face_W','south_face_W']
    return result


def make(partial=False):
    locations=layout()
    source={}
    loads=speaker.inputs()
    power=E/'review-device-inputs.json'
    inputs=read(power)
    assert not inputs['release'] and not inputs['hardware_verified']
    assert inputs['plan']==plan.validate(inputs['records'],plan.reference())
    assert inputs['reader']==sha(HERE.parent/'heat/review_sources.py') and set(LOADS)==set(inputs['records'])
    assert all(sha(E/k)==v for k,v in inputs['sources'].items())
    records=[]
    for mode,h in product(MODES,(1.,.5)):
        if partial and mode=='shielded':continue
        jobs=[(s,'nominal')for s in LOADS]+[('325-drive-64',v)for v in ('close','thin')]
        for signal,state in jobs:
            if partial and state!='nominal':continue
            records.append(load(locations,source,mode,h,signal,state,inputs,loads))
    if not partial:
        assert {r['speaker']['key'] for r in records}==set(loads[1])
        assert len(records)==4*(len(LOADS)+2) and sum('fields'in r for r in records)==2*len(LOADS)
    simplified={t:{k:{m:row[m]for m in ['A','W','type','note']}for k,row in r['parts'].items()}
                for t,r in inputs['records'].items()}
    payload=dict(boards=locations,signals=LOADS,signalOrder=list(LOADS),records=records,release=False,
                 sources=dict(parts=sha(power),adapter=sha(Path(speaker.__file__)),speaker=loads[2]),loss=simplified,
                 hardware_verified=False,partial=partial,code=sha(Path(__file__)))
    return 'window.reviewSet='+json.dumps(payload,separators=(',',':'),ensure_ascii=False,allow_nan=False)+';\n'


if __name__=='__main__':
    pilot='--pilot'in sys.argv
    d=make(pilot)
    if pilot:print('review_fields.py','read-only subset',len(d))
    else:
        if '--check'in sys.argv:assert DATA.read_text()==d
        else:DATA.write_text(d)
        print('review_fields.py',len(d),sha(DATA))
