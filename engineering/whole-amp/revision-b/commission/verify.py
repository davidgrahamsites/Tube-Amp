"""Exercise the analysis pipeline on generated signals only. Retain no sample copies."""
from copy import deepcopy
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import numpy as np
import compare
from watts import require

HERE=Path(__file__).resolve().parent
E=HERE.parent/'evidence'


def samples(rate,i,thd=.047,mode=''):
    t=np.arange(round(.1*rate))/rate
    u=2*np.pi*(1000.21 if mode=='off' else 1000)*t+.07*i
    a=20*(.0001*i+1) if mode=='level' else 20
    if mode=='high': a=22
    v=a*(np.sin(u)+thd*np.sin(2*u+.2))+.04
    if mode=='unstable': v[len(v)//2:]*=.75
    if mode=='extra': v+=.2*np.cos(2*np.pi*1300*t)
    if mode=='alias': v+=2*np.sin(2*np.pi*45000*t)
    if mode=='gap': t[300]+=2./rate
    if mode=='nan': v[77]=np.nan
    out=io.StringIO()
    np.savetxt(out,np.c_[t,v],delimiter=',',fmt='%.14g',header='time_s,signal_V',comments='')
    return out.getvalue().encode()


def case():
    q={k:'Synthetic '+k for k in compare.TEXT}
    q.update(hot_resistance_ohm=8.,resistance_bound_ohm=.05,fundamental_bound_Vrms=float(.01*np.sqrt(200)),
             THD_bound_points=.1,valid_low_V=-28.,valid_high_V=28.,max_half_change_fraction=.003,
             max_phase_shift_deg=.5,tone_Hz=1000,minimum_duration_s=.1,passband_Hz=15000,captures=[])
    files={}
    for i,fs in enumerate((48000,48000,96000,96000)):
        name=f'sim-{i}.csv'
        raw=files[name]=samples(fs,i)
        q['captures'].append(dict(csv=name,sha256=sha256(raw).hexdigest(),run_id=f'test-{i}',rate_Hz=fs,
                                  capture_check='Generated',timing_check='Declared clock'))
    return q,files


def expect_rejection(fn):
    try:
        fn()
    except ValueError as err:
        return str(err)
    raise AssertionError('Invalid trace accepted')


def check():
    original,files=case()
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        for k,s in files.items(): (folder/k).write_bytes(s)
        f=folder/'run.json'
        f.write_text(json.dumps(original))
        data=compare.run(f)
    for d in data['observations']:
        v=d['summary']
        assert abs(v['P1_W']-25)<1e-9 and abs(v['THD_pct']-4.7)<1e-9
        assert abs(v['Pac_W']-25.055225)<1e-9 and abs(v['dc_W']-.0002)<1e-10
        assert abs(v['residual_W'])<1e-10
        assert np.allclose(v['P1_interval_W'],[24.350310559,25.662893082],rtol=1e-9)
    assert data['comparison']['below_model_5pct_screen']
    assert data['comparison']['contains_25W_in_each'] and not data['comparison']['operation_authorized']
    failures={}
    def reject(cfg,source,name):
        failures[name]=expect_rejection(lambda:compare.review(cfg,source.__getitem__))
    for k,val in [('hot_resistance_ohm',0),('resistance_bound_ohm',8),('passband_Hz',9900),
                  ('filter_evidence',''),('calibration','TBD'),('valid_high_V',19),
                  ('minimum_duration_s',.25),('tone_Hz',1001),('fundamental_bound_Vrms',0)]:
        reject(dict(original,**{k:val}),files,k)
    for name,mode in [('sample gap','gap'),('nonfinite','nan'),('drift','unstable'),('tone offset','off'),
                      ('raw scope codes','raw')]:
        f=dict(files)
        q=deepcopy(original)
        raw=samples(48000,0,mode=mode) if mode!='raw' else b'index,raw_code\n0,125\n1,126\n'
        f['sim-0.csv']=raw
        q['captures'][0]['sha256']=sha256(raw).hexdigest()
        reject(q,f,name)
    reject(original,{**files,'sim-0.csv':files['sim-1.csv']},'changed waveform')
    q=deepcopy(original)
    q['captures'][2]['rate_Hz']=48000
    reject(q,files,'one high-rate repeat')
    q=deepcopy(original)
    q['captures'][1]['sha256']=q['captures'][0]['sha256']
    reject(q,files,'copied record')
    extras={}
    for a in ['high','extra','alias','limit']:
        q=deepcopy(original)
        f=dict(files)
        selected=q['captures'][:2] if a=='high' else q['captures']
        for i,r in enumerate(selected):
            raw=samples(r['rate_Hz'],i,.0495 if a=='limit' else .047,a)
            f[r['csv']]=raw
            r['sha256']=sha256(raw).hexdigest()
        d=compare.review(q,f.__getitem__)
        check=d['comparison']
        extras[a]=dict(first=d['observations'][0]['summary'],second_rate=d['observations'][2]['summary'],
                       all_four=[dict(rate_Hz=v['info']['rate_Hz'],sha256=v['info']['sha256'],summary=v['summary'])
                                 for v in d['observations']],comparison=check)
        if a=='high': assert not check['P1_common_interval']
        if a=='alias':
            assert not check['THD_common_interval'] and not check['below_model_5pct_screen']
            for v in d['observations']:
                low=v['info']['rate_Hz']==48000
                s=v['summary']
                assert abs(s['Pac_W']-25.305225)<1e-10
                assert abs(s['residual_W']-(0 if low else .25))<1e-10
                assert abs(s['THD_pct']-(np.hypot(4.7,10.) if low else 4.7))<1e-10
                raw=f[v['info']['csv']]
                y=np.loadtxt(io.BytesIO(raw),delimiter=',',skiprows=1)[:,1]
                spectrum=2*abs(np.fft.rfft(y))/len(y)
                assert abs(spectrum[300 if low else 4500]-2)<1e-10
                if not low: assert spectrum[300]<1e-10
        if a=='extra': assert abs(extras[a]['first']['residual_W']-.0025)<1e-10
        if a=='limit': assert not check['below_model_5pct_screen']
    assert len(failures)==17
    print("Alias same input",[(q["rate_Hz"],round(q["summary"]["Pac_W"],6),round(q["summary"]["THD_pct"],6),round(q["summary"]["residual_W"],6)) for q in extras["alias"]["all_four"]])
    return dict(scope='Software checks only. Generated signals. No instrument connected.',measurements=0,
        trial=data,comparisons=extras,rejections=failures,source_hashes={p.name:sha256(p.read_bytes()).hexdigest()
          for p in sorted([HERE/'watts.py',HERE/'compare.py',HERE/'verify.py',compare.TOOLS/'signals.py',
                           compare.TOOLS/'check_capture.py'])})


def run(write):
    result=check()
    for name,record in [('power-record-template',compare.TEMPLATE),('power-record-tests',result)]:
        path=E/(name+'.json')
        if write:
            if name.endswith('template') and path.is_file():
                require(json.loads(path.read_text())==record,'Keep filled templates intact')
            path.write_text(json.dumps(record,indent=2,allow_nan=False)+'\n')
        saved=json.loads(path.read_text())
        if name.endswith('template'):
            assert saved==record
        else:
            assert saved['source_hashes']==record['source_hashes']
            assert saved['rejections']==record['rejections']
            for rec in ('P1_range_W','THD_range_pct'):
                assert np.allclose(saved['trial']['comparison'][rec],record['trial']['comparison'][rec],rtol=1e-10)
    print(len(result['rejections']),'expected refusals',result['trial']['comparison'])


if __name__=='__main__':
    if sys.argv[1:] not in (['--write'],['--check']):
        raise SystemExit('Use --write or --check')
    run(sys.argv[1]=='--write')
