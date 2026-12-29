"""Match each heat case to the external 8 ohm load in the same electrical window."""
from pathlib import Path
from hashlib import sha256
import json
import sys

HERE=Path(__file__).resolve().parent
E=HERE.parent/'evidence'
SOURCE=HERE.parent/'screens/evidence'
sys.path.insert(0,str(HERE.parent/'heat'))
from review_cases import LINES


def inputs():
    signatures={}
    profiles={}
    for name in ('review','current'):
        f=SOURCE/(name+'.json')
        raw=f.read_bytes()
        doc=json.loads(raw)
        assert not doc['hardware_verified'] and not doc['release']
        signatures[f.name]=sha256(raw).hexdigest()
        for key,p in doc['profiles'].items():
            assert key not in profiles
            profiles[key]=p
    paths=doc['power_paths']
    assert profiles.keys()==paths.keys() and len(profiles)==19
    return profiles,paths,signatures


def match(source,circuit,tag):
    profiles,paths,_=source
    i=circuit['index']
    a=circuit['amplifier']
    n=circuit['steps']
    assert LINES[i]==circuit['line_V']
    assert tag==(str(i)+('-fine' if n==256 else '') if a=='reference' else f'{i}-{a}-{n}')
    label='waves' if a=='reference' else a
    key=f'{label}-{LINES[i]}-{n}'
    p=profiles[key]
    assert p['fixture']==circuit['fixture'] and p['steps']==n and p['line_V']==LINES[i]
    assert p['filter_pF']==circuit['feedback_pF'] and p['drive_mVpk']==circuit['drive_mVpk']
    assert len(p['windows'])==len(paths[key])==2
    for win,path in zip(p['windows'],paths[key],strict=True):
        assert win['end_s']==path['end_s']
        z=path['load']
        assert abs(z['resistor_W']-8*z['rms_A']**2)<1.e-9
        assert abs(z['resistor_W']-z['other_and_dc_W']-z['fundamental_W'])<1.e-9
        assert min(z.values())>=0
    assert z['fundamental_W']==circuit['output_W']
    return dict(key=key,endpoint_s=path['end_s'],**z)


if __name__=='__main__':
    source=inputs()
    for f in sorted(E.glob('review-wide-target-1-*-nominal.json')):
        doc=json.loads(f.read_text())
        r=match(source,doc['circuit'],doc['signal'])
        print(r['key'],round(r['fundamental_W'],6),round(r['resistor_W'],6))
