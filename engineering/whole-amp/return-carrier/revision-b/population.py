"""T05-B changes only the filter population and the level control pull resistors."""
from copy import deepcopy
from pathlib import Path
import json,sys

HERE=Path(__file__).resolve().parent
D=HERE.parent
sys.path.insert(0,str(D/'design'))
import parts as base

PRIOR=base.parts
R=D.parent/'revision-b'
FIT=R/'return-duration'
A=D/'evidence/pin-map.json'
LIST={'R3':'C2692823','R4':'C394543','R6':'C394535','C4':'C47345134','C5':'C113826',
      'C6':'C165734','C7':'C107121','C8':'C1828','C9':'C50767271'}


def read(file):return json.loads(file.read_bytes())


def contract():
    rows=PRIOR()
    assert base.native_map(rows)==read(A)
    options=[a for f in ['resistors','timing-parts']for a in read(FIT/(f+'.json'))['offers']]
    for key,code in LIST.items():
        item,=[x for x in options if x['product']['productCode']==code]
        assert item['url'].startswith('https://item.szlcsc.com/')
        row=rows[key]
        signal=key.startswith('C')
        detail='Trial C0G part. Select by installed total.'if signal else 'Trial 10 ppm/K grade. Confirm lot.'
        if key in ('C6','C9'):
            detail='Starting example only. Select after including board stray. Hold for measurement.'
        row['fields']={'Trial part':item['product']['productModel'],'China code':code,'Carrier note':detail}
    assert [rows[k]['fields']['Trial part']for k in ('R3','R4','R6')]==[
        'PTFR0603B43K2N9','PTFR0603B5K10N9','PTFR0603B10K0N9']
    rows['R4']['value']='5.10k'
    for name,source,nets in [('R13','R1',['BENCH_15V','MUTE_CMD']),('R15','R3',['MUTE','GND']),('R16','R12',['MODE_BD','GND'])]:
        row=deepcopy(rows[source])
        row['pins']={'1':nets[0],'2':nets[1]}
        row['fields']['Carrier note']='Control bias trial. Verify pin current during rail loss.'
        rows[name]=row
    assert all(rows[k]['value']=='100k' for k in ['R8','R11','R14'])
    assert [rows[k]['fields']['China code']for k in ('R13','R15','R16')]==['C469656','C2692823','C705768']
    assert [rows[k]['pins']for k in ('J3','J4','J5')]==[read(A)[k]['pins']for k in ('J3','J4','J5')]
    return rows


def check(rows):
    a=read(A)
    b=base.native_map(rows)
    assert set(b)-set(a)=={'R15','R16'} and len(b)==61
    assert sum(len(x['pins'])for x in b.values())==145
    assert all(a[k]['pins']==b[k]['pins']and a[k]['footprint']==b[k]['footprint'] for k in a)
    assert sorted(k for k in a if a[k]!=b[k])==sorted([*LIST,'R13'])
    assert sorted(k for k in a if a[k]['value']!=b[k]['value'])==['R13','R4']
    return b


if __name__=='__main__':
    home=Path(sys.argv[1]).resolve()
    assert D.parents[2]not in home.parents
    home.mkdir(exist_ok=True,parents=True)
    expected=check(contract())
    path=home/'intent.json'
    if '--check'in sys.argv:assert read(path)==expected
    else:path.write_text(json.dumps(expected,indent=1,ensure_ascii=False)+'\n')
    print('population.py',len(expected),'refs and 145 pins. Zero pin changes in the reference set.')
