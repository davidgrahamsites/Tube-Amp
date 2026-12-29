"""Re-read six earlier pulse traces. Report coherent power and spectral references only."""
import json
import numpy as np
from pathlib import Path
import sys
from hashlib import sha256
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
REV=HERE.parent
E=REV/'evidence'
sys.path.insert(0,str(REV/'signal'))
import carrier_meter as meter

HZ=20000


def sha(p):
    return sha256(p.read_bytes()).hexdigest()


def load(stem):
    record=json.loads(stem.with_suffix('.json').read_bytes())
    waves=stem.with_suffix('.npz')
    assert not record['release'] and not record['hardware_verified']
    assert sha(waves)==record.get('sha',record.get('trace'))
    with np.load(waves,allow_pickle=False) as f:
        w={k:f[k] for k in f.files}
    t=w.pop('t')
    assert t[0]==0 and abs(t[-1]-18/HZ)<1e-10 and min(np.diff(t))>0
    assert all(t.shape==a.shape and np.isfinite(a).all() for a in w.values())
    return record,t,w


def metrics(t,w,deck,q):
    def peak(name,first=18,last=18):
        n=last-first+1
        x=(first-1+np.arange(8192*n)/8192)/HZ
        v=np.interp(x,t,w[name])
        return float(2*abs(np.fft.rfft(v-v.mean())[n])/len(v))
    assert max(abs(peak('pedal',j,j)-1.35) for j in range(14,19))<2.e-6
    with patch.object(meter,'SWITCH',q['switch_ohm']):
        rows=[meter.cycle(t,w,HZ,deck,j,q['pf'])for j in range(14,19)]
    last=[peak('fx_return',j,j)for j in range(14,19)]
    def mean(key):return float(np.mean([r[key] for r in rows]))
    def leg(key):return float(np.mean([r['rms_A'][key]**2 for r in rows])**.5)
    def loss(key):return float(np.mean([r['losses_W'][key+'_P']+r['losses_W'][key+'_N']for r in rows]))
    return dict(cycles_14_to_18_V=last,cycle_18_V=last[-1],five_V=peak('fx_return',14),
         positive_A=leg('positive'),negative_A=leg('negative'),peak_A=max(r['peak_A']for r in rows),
         five_output_W=mean('output_W'),five_common_W=mean('common_W'),five_filter_A=mean('filter_A'),
         switch_W=loss('switch'),chokes_W=loss('choke'),mean_residual_W=mean('error_W'),
         max_residual_W=max(abs(r['error_W']) for r in rows))


def make(folder):
    source=E/'choke-fitted.json'
    cases=json.loads(source.read_bytes())['cases']
    hashes={p.name:sha(p) for p in [source,Path(__file__),Path(meter.__file__),
       REV/'return-match'/'tone_hold.py',*(REV/'driven'/s for s in ('aligned.py','command.py','pulse.py')),
       *(REV.parent/'tools'/s for s in ('check_return_pedal_pwm.py','return_playing_stimulus.py'))]}
    def get(key):
        f=folder/'driven'/key
        hashes[f'{key}.json']=sha(f.with_suffix('.json'))
        return f,load(f)
    rows=[]
    for i in (1,2):
        rec=cases[i-1]
        file,(a,tt,ww)=get(f'choke-{i}')
        assert a['fixture']==rec['fit']['transient'] and a['request']==rec['request']
        assert a['capture']==hashes['tone_hold.py'] and a['script']==hashes['command.py']
        deck=file.with_suffix('.cir').read_text()
        hashes[f'choke-{i}.cir']=sha(file.with_suffix('.cir'))
        ref=metrics(tt,ww,deck,a['request'])
        assert abs(ref['cycle_18_V']-rec['level']['fundamental_Vpk'])<1e-7
        assert abs(ref['five_common_W'])<1.e-7
        pairs=[]
        for khz in (376,400,424):
            _,(b,t,w)=get(f'aligned-choke-{i}-{khz}-10')
            assert b['source_trace']==a['trace'] and b['key']==a['key']==f'choke:{i}'
            assert b['ns']==10 and b['edge_ns']==4 and b['khz']==khz and b['cycles']==18
            assert b['area_error_V']<1.e-8 and b['step_limit']==5000
            assert len(b['code'])==5 and all(hashes[k]==v for k,v in b['code'].items())
            assert max(np.diff(t))<=10.001e-9 and khz*5%20==0
            z=metrics(t,w,deck,a['request'])
            delta=[x-y for x,y in zip(ref['cycles_14_to_18_V'],z['cycles_14_to_18_V'],strict=True)]
            pairs.append(dict(kHz=khz,trace=b['sha'],fixture=b['fixture'],steps=len(t),pulse=z,
                drop_V=delta[-1],largest_delta_V=max(delta),five_drop_V=ref['five_V']-z['five_V'],
                delta_output_W=z['five_output_W']-ref['five_output_W']))
        rows.append(dict(case=a['key'],trace=a['trace'],averaged=ref,aligned=pairs))
    assert abs(rows[0]['aligned'][1]['pulse']['cycle_18_V']-124.507849635)<1.e-8
    return dict(inputs=hashes,rows=rows,hardware_verified=False,release=False)


if __name__=='__main__':
    assert __debug__
    payload=make(Path(sys.argv[1]))
    out=HERE/'pulse-reference.json'
    if '--save' in sys.argv:
        out.write_text(json.dumps(payload,allow_nan=False,indent=1)+'\n')
    assert json.loads(out.read_bytes())==payload
    for row in payload['rows']:
        print(row['case'],row['averaged']['cycle_18_V'])
        for x in row['aligned']:
            p=x['pulse']
            print(x['kHz'],*[round(j,8)for j in (p['cycle_18_V'],x['drop_V'],x['largest_delta_V'],
             x['five_drop_V'],x['delta_output_W'],p['five_common_W'],p['max_residual_W'],p['peak_A'])])
