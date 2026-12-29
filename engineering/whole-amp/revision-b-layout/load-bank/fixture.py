"""Read the project fixture and Drive windows. Export a separate, unapproved comparison."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import math
from network import compare

HERE=Path(__file__).resolve().parent
L=HERE.parent
CURRENT=L.parent.parent/'component-selection/current-build/speaker-load-offer.json'
SCREENS=L/'screens/evidence/current.json'
OUT=L/'evidence/load-bank.json'
PART='MOR03SJ0120A10'
GOAL=60.


def loads():
    data=json.loads(SCREENS.read_text())
    assert not data['hardware_verified'] and not data['release']
    runs={}
    for key,windows in data['power_paths'].items():
        if not key.startswith(('drive-','clean-')):continue
        hi=max(windows,key=lambda w:w['load']['resistor_W'])
        row=hi['load']
        assert math.isclose(row['rms_V']**2/8,row['resistor_W'],abs_tol=1.e-9)
        assert math.isclose(row['rms_A']**2*8,row['resistor_W'],abs_tol=1.e-9)
        assert math.isclose(row['fundamental_W']+row['other_and_dc_W'],row['resistor_W'])
        if key.startswith('drive-'):
            assert row['resistor_W']==data['home_load']['cases'][key]['load_W']
        runs[key]=dict(end_s=hi['end_s'],**row)
    assert set(runs)=={'clean-220-64','drive-132-64','drive-220-64','drive-220-128','drive-242-64'}
    return runs


def make():
    fixture=json.loads(CURRENT.read_text())
    diy=fixture['diy_resistor_bank']
    assert not diy['bench_verified'] and fixture['home_max_continuous_total_W']==26
    assert fixture['rows'][0]['part']==PART and fixture['rows'][0]['supplier_code']=='C73380'
    assert diy['maker_rating_W_per_part_at_or_below_70C_ambient']==3
    assert diy['nominal']['resistor_ohm']==12 and diy['mainland']['minimum_and_increment_pcs']==10
    trials=loads()
    upper=max(r['resistor_W']for r in trials.values())
    assert 53.<upper<GOAL
    cases=compare(12,.05,[upper,GOAL])
    assert len(cases)==36
    for q in cases:
        assert q['held_W_part_W']>0 and q['held_V_part_W']>0
        if q['count']==54:
            assert max(q['held_W_part_W'],q['held_V_part_W'])<3
            assert max(q['held_W_part_V'],q['held_V_part_V'])<6
    return dict(bench_verified=False,operation_authorized=False,order=0,release=False,
                screen_W=GOAL,reference_W=upper,part=PART,rating_W=3,source=diy['maker_ratings'],
                mainland_url=diy['mainland']['url'],listing_date=diy['checked_on'],
                quantity_step=10,temperature_coefficient_ppm_K=350,scope='8 ohm speaker tap. Static resistors only. Nominal, fixed total watts and fixed RMS voltage are separate cases.',
                code={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),HERE/'network.py',CURRENT)},
                windows=trials,comparisons=cases)


if __name__=='__main__':
    d=make()
    data=json.dumps(d,indent=2,allow_nan=False)+'\n'
    if '--check'in sys.argv:assert data==OUT.read_text()
    else:OUT.write_text(data)
    print('fixture.py',len(d['windows']),d['reference_W'],len(d['comparisons']),sha256(data.encode()).hexdigest())
