"""Retain the failures in the wet-level calculation. Keep a separate voltage test for both capacitors."""
from pathlib import Path
import sys
from math import pi
from wet_cross import E,LEVEL,MAX_GAIN_ERROR,MAX_PORT_ERROR,sha,seed
from positions import read,dump

HERE=Path(__file__).resolve().parent


def merge(folder):
    files=[E/'loss-wet.json',HERE/'wet_ripple.py',HERE/'wet_cross.py',Path(seed.__file__),Path(seed.cal.__file__),
           Path(seed.cal.base.__file__),Path(seed.cal.base.bias.__file__),E/'reverb-geometry.json']
    inputs={p.name:sha(p) for p in files}
    points=[]
    rejected=[]
    rows=[]
    for arch in ['arm64','x86_64']:
        rec=read(folder/f'wet-response-{arch}.json')
        assert rec['inputs']==inputs and len(rec['runs'])==15 and rec['platform']==arch
        for r in rec['runs']:
            name=r['stimulus']
            level=r['level_V']
            check=r['port_within'] and r['gain_within'] is not False
            if not check:rejected.append(dict(arch=arch,command_V=level,stimulus=name,
                 gain_error=r['delta_gain'],port_error_V=r['port_error_V']))
            assert r['port_within']==(r['port_error_V']<MAX_PORT_ERROR)
            if r['gain_within'] is not None:assert r['gain_within']==(abs(r['delta_gain'])<MAX_GAIN_ERROR)
            points.append(dict(arch=arch,**{k:v for k,v in r.items() if k!='branches'}))
            for d in r['branches']:
                rows.append(dict(arch=arch,stimulus=name,freeze=r['freeze'],target_V=level,
                                 consistent=check,**d))
    assert len(rows)==60 and len(points)==30
    bounds={}
    for k,c in [('C630',1.e-11),('C631',1.e-9)]:
        high=max(q['parts'][k]['W'] for q in rows)
        clean=max(q['parts'][k]['W'] for q in rows if q['consistent'] and not q['freeze'])
        a=2*pi*20000*c
        p=.1*a*a
        assert p>high
        bounds[k]=dict(cap_F=c,maximum_response_W=high,compared_only_W=clean,
                     terminal_rms_V=1.,f_Hz=20000,series_ohm=.1,rms_A=a,trial_W=p)
    for pt in (False,True):
        pair=[q for q in points if q['level_V']==LEVEL and q['stimulus']=='audio' and q['freeze']==pt]
        assert len(pair)==2
        print('wet_limits.py',pt,[q['model_gain'] for q in pair],abs(pair[0]['model_gain']-pair[1]['model_gain']))
    print('wet_limits.py',len(rejected),'comparisons outside the limits',bounds)
    dump(E/'wet-ripple.json',dict(inputs={**inputs,Path(__file__).name:sha(Path(__file__))},
           calibration_check=MAX_GAIN_ERROR,load_check_V=MAX_PORT_ERROR,points=points,rejected=rejected,
           audio_rms_V=1.,command_rms_V=.01,rows=rows,independent=bounds,hardware_verified=False,release=False,
           scope='Linear response at 20 Hz intervals through 20 kHz. Audio and control ports driven one at a time. Force the first K3 port with 110 kΩ or 10 kΩ plus 0.1 Ω. Compare the new load directly and through an admittance update. At 3.75 V freeze the control current as a diagnostic only. Retain failed points. Use the independent capacitor voltage trials for the heat screen.'))


if __name__=='__main__':merge(Path(sys.argv[1]))
