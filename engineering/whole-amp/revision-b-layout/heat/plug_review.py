"""Pair and audit all three filled Power geometries before publishing thermal results."""
from pathlib import Path
from hashlib import sha256
from functools import lru_cache
import json
import sys
import numpy as np

L=Path(__file__).resolve().parents[1]
E=L/'evidence'
FOLDERS={'old':E,'plug':L/'mating/evidence','spread':L/'spread/evidence'}
DICE=('D3','D4','D5','D6')
SIGNALS=('453-drive-64','325-drive-64','102')
MODES=('target','shielded')
DEST=E/'plug-study.json'


def read(path):return json.loads(path.read_bytes())


@lru_cache(None)
def sha(path):return sha256(path.read_bytes()).hexdigest()


def cases():
    for mode in MODES:
        yield mode,.5,SIGNALS[0]
        for signal in SIGNALS:yield mode,1.,signal
    yield 'target',2.,SIGNALS[0]


def controls(mode,h):
    if mode=='target' and h==1.:return ['pads','scaled','fixed','middle','long','weak']
    return ['pads','scaled','weak']


def body(data,key):
    die=data['devices'][key]
    q=die['power_W']
    x,y=die['pad_C']
    r=die['lead_pair_K_W']
    assert abs(die['body_C']-(x+y)/2-r*q)<1.e-9
    p1,p2=die['to_pad_W']
    assert abs(p1+p2-q)<1.e-10 and abs(p1-(q/2+(y-x)/(4*r)))<1.e-10
    return die['body_C']


def record(item):
    board=item['board']['power']
    control=item['trial']=='pads'
    assert abs(item['conservation_error_W'])<1.e-6
    assert board['peak_C']==max(a['peak_C']for a in board['layers'])
    assert len(board['layers'])==8
    die={}if control else {key:body(item,key) for key in DICE}
    if not control:
        for key,x in item['devices'].items():
            assert abs(x['power_W']-item['branch_W'][key])<1.e-12
    face=max(board['layers'],key=lambda r:r['peak_C'])
    return dict(trial=item['trial'],power_peak_C=board['peak_C'],power_xy_mm=face['xy_mm'],
         front=board['front'],back=board['back'],land_C={k:q['peak_C']for k,q in item['land_C'].items()},
         diode_C=die,max_diode_C=max(die.values())if die else None,
         R503_C=None if control else item['devices']['R503']['body_C'],copper_W=item['watts']['copper_local'],
         loss_mW={n:q['local_W']*1000 for n,q in item['paths'].items()},residual_W=item['conservation_error_W'])


def build():
    dependencies=[Path(__file__)]
    layouts={}
    for name,folder in FOLDERS.items():
        geo=folder/'power-geometry.json'
        dependencies.append(geo)
        layouts[name]=read(geo)['pcb_hash']
        if name!='old':assert layouts[name]==read(folder/'checks.json')['audit']['board_hash']
    assert len(set(layouts.values()))==3
    assert read(FOLDERS['plug']/'power-geometry.json')['parts']==read(FOLDERS['spread']/'power-geometry.json')['parts']
    runs=[]
    count=0
    worst=0.
    for mode,h,signal in cases():
        group={}
        stamp=None
        for name,identity in layouts.items():
            file=E/f'plug-{name}-{mode}-{h:g}-{signal}.json'
            data=read(file)
            assert data['layout']==name and data['signal']==signal
            assert data['condition']==mode and data['pitch_mm']==h
            assert data['pcb_hash']==identity and not data['release'] and not data['hardware_verified']
            for path,token in data['inputs'].items():
                assert sha(L.parent/path)==token,path
            field=file.with_suffix('.npz')
            assert data['fields']==dict(name=field.name,hash=sha(field))
            dependencies.extend((file,field))
            rows=data['rows']
            assert [r['trial']for r in rows]==controls(mode,h)
            assert all(v['mm']==h and v['case']==int(signal.split('-')[0])for v in rows)
            assert all(v['condition']==rows[0]['condition']for v in rows)
            compare=(data['drive_hash'],rows[0]['condition'],rows[0]['branch_W'],rows[0]['watts']['device'])
            if stamp is None:stamp=compare
            assert stamp==compare
            assert all(r['branch_W']==compare[2] and r['watts']['device']==compare[3]for r in rows)
            with np.load(field)as raw:
                faces=raw['scaled']
                assert faces.shape==(2,int(np.ceil(123/h)),int(np.ceil(398/h)))
                for values,k in zip(faces,['front','back'],strict=True):
                    peak=rows[1]['board']['power'][k]
                    assert abs(np.nanmax(values.astype(float))-peak['peak_C'])<.00002
                    i,j=np.floor(np.array(peak['xy_mm'])/h).astype(int)
                    assert abs(float(values[j,i])-peak['peak_C'])<.00002
            group[name]=dict(file=file.name,rows=[record(r)for r in rows])
            count+=len(rows)
            worst=max(worst,max(abs(r['conservation_error_W'])for r in rows))
        runs.append(dict(mode=mode,h=h,signal=signal,settings=stamp[1],branch_W=stamp[2],device_W=stamp[3],
                         layouts=group))
    assert count==108
    return dict(layouts=layouts,runs=runs,count=count,largest_balance_error_W=worst,
        inputs={str(p.relative_to(L)):sha(p)for p in dependencies},release=False,hardware_verified=False,
        purpose='A matched comparison of heated board cells, diode lead paths and local copper losses. No insulation, assembly or hardware acceptance.')


if __name__=='__main__':
    product=build()
    if '--check'in sys.argv:assert read(DEST)==product
    else:DEST.write_text(json.dumps(product,indent=1,allow_nan=False)+'\n')
    print('plug_review.py',product['count'],product['largest_balance_error_W'])
