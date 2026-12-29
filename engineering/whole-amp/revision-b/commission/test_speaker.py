"""Exercise simultaneous speaker measurements with generated data. Keep no waveform copies."""
from copy import deepcopy
from hashlib import sha256
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import numpy as np
import speaker_record as reader
from watts import require
from reactive import phasors,timing
from verify import expect_rejection

HERE=Path(__file__).resolve().parent
E=HERE.parent/'evidence'


def capture(fs,index,fault=''):
    t=np.arange(int(fs*.1))/fs
    phi=2*np.pi*1000*t+.17*index
    lag=(90 if fault=='quadrature' else 30)*np.pi/180
    v=np.sqrt(2)*(16*np.sin(phi)+.8*np.sin(3*phi))+.05
    i=np.sqrt(2)*(1.5*np.sin(phi-lag)+.045*np.sin(3*phi-np.pi/3))+.01
    if fault=='reverse':i=-i
    if fault=='slip':i[len(i)//2:]=np.roll(i,1)[len(i)//2:]
    if fault=='drift':v[len(v)//2:]*=.99
    if fault=='gap':t[67]+=1/fs
    if fault=='nan':i[33]=np.nan
    if fault=='mismatch':i*=.75
    if fault=='alias':
        z=np.sqrt(2)*np.sin(2*np.pi*45000*t-.51*index)
        i+=.15*z
    b=io.StringIO()
    if fault=='missing':
        np.savetxt(b,np.c_[t,v],header='time_s,signal_V',delimiter=',',fmt='%.15g',comments='')
    else:
        np.savetxt(b,np.c_[t,v,.1*i],header='time_s,input_V,output_V',delimiter=',',fmt='%.15g',comments='')
    return b.getvalue().encode()


def case(fault=''):
    data={k:'Generated '+k for k in reader.TEXT}
    data.update(sensor_V_per_A=.1,phase_bound_deg=.5,relative_delay_bound_s=1.e-6,
         waveform_bound_Vrms=.08,waveform_bound_Arms=.01,terminal_min_V=-26.,terminal_max_V=26.,
         sense_min_V=-.25,sense_max_V=.25,tone_Hz=1000,minimum_duration_s=.1,
         max_half_change_fraction=.003,max_phase_shift_deg=.5,passband_Hz=15000.,
         channel_map=reader.ROLE,captures=[])
    files={}
    for j,rate in enumerate([48000,48000,96000,96000]):
        name=f'trial-{j}.csv'
        blob=files[name]=capture(rate,j,fault if fault!='mismatch' or j==3 else '')
        data['captures'].append(dict(run_id=f'trial-{j}',csv=name,sha256=sha256(blob).hexdigest(),rate_Hz=rate,
                                     capture_check='Synthetic',timing_check='Generated'))
    return data,files


def applied(fault):
    data,files=case(fault)
    return reader.review(data,files.__getitem__)


def agreement(q):
    p=24*np.cos(np.pi/6)
    assert np.isclose(q['real_W'],p+.0185,rtol=0,atol=1.e-9)
    expected=[p,.018,.0005,30.,5.,3.,.86]
    terms=('P1_W','H2_through_H10_W','DC_W','voltage_minus_current_deg','voltage_THD_pct',
           'current_THD_pct','fundamental_phase_bound_deg')
    assert np.allclose([q[n] for n in terms],expected,rtol=0,atol=1.e-9)
    assert abs(q['other_W'])<1.e-9 and abs(q['Z1_ohm'][1]-16/3)<1.e-9 and not q['check_polarity']
    assert q['real_interval_W'][0]<q['real_W']<q['real_interval_W'][1]
    assert q['P1_interval_W'][0]<q['P1_W']<q['P1_interval_W'][1]


def time_test():
    n=4800
    fs=48000
    t=np.arange(n)/fs
    x=np.cos(2*np.pi*t*1000)+.1*np.sin(2*np.pi*t*9000)+.07
    def shifted(dt):return np.cos(2*np.pi*(t+dt)*1000)+.1*np.sin(2*np.pi*(t+dt)*9000)+.07
    tests=0
    for dt in (1.e-6,90.e-6,.0009):
        bound=timing(phasors(x),fs,dt)
        for v in np.linspace(-dt,dt,81):
            assert np.sqrt(np.mean((x-shifted(v))**2))<=bound+1.e-10
            tests+=1
    assert timing(phasors((-1.)**np.arange(n)),fs,1.e-9)>=1.99999
    return tests


def check():
    q,files=case()
    fails={}
    with TemporaryDirectory() as name:
        folder=Path(name)
        for path,raw in files.items():(folder/path).write_bytes(raw)
        config=folder/'run.json'
        config.write_text(json.dumps(q))
        trial=reader.run(config)
        modified=deepcopy(q)
        modified['captures'][0]['csv']='../trial-0.csv'
        config.write_text(json.dumps(modified))
        fails['outside']=expect_rejection(lambda:reader.run(config))
    for row in trial['observations']:agreement(row['speaker'])
    for k,v in {'phase_bound_deg':-1,'relative_delay_bound_s':0,'sensor_V_per_A':0,'terminal_min_V':-18,
                'sense_max_V':.15,'waveform_bound_Arms':1.6,'deskew_record':'TBD','simultaneity_evidence':'',
                'polarity_check':'unknown','channel_map':'swap','tone_Hz':1000.15,'passband_Hz':9999,
                'calibration':'-','filter_evidence':'','minimum_duration_s':.2}.items():
        fails[k]=expect_rejection(lambda:reader.review(dict(q,**{k:v}),files.__getitem__))
    for fault in ('missing','gap','nan','drift','slip'):
        fails[fault]=expect_rejection(lambda:applied(fault))
    for k in ('csv','sha256','rate_Hz','run_id'):
        bad=deepcopy(q)
        bad['captures'][3][k]=q['captures'][0][k]
        fails[k]=expect_rejection(lambda:reader.review(bad,files.__getitem__))
    fails['digest']=expect_rejection(lambda:reader.review(q,lambda x:files[x]+b'\n'))
    reverse,quad,alias,mismatch=map(applied,('reverse','quadrature','alias','mismatch'))
    assert reverse['comparison']['suspect_polarity_or_low_resolution']
    assert max(x['speaker']['real_W'] for x in reverse['observations'])<0
    assert quad['comparison']['suspect_polarity_or_low_resolution']
    assert not mismatch['comparison']['real']['common_interval']
    alias_i=[r['speaker']['current_THD_pct'] for r in alias['observations']]
    assert min(alias_i[:2])>8 and max(alias_i[2:])<3.001
    assert not trial['comparison']['operation_authorized']
    tests=time_test()
    sources=[HERE/n for n in ('speaker_record.py','reactive.py','compare.py','watts.py','verify.py')]+[
        Path(__file__),reader.compare.TOOLS/'signals.py',reader.compare.TOOLS/'check_capture.py',
        HERE.parents[1]/'tools/reduce_return_winding_power_balance.py']
    return dict(hardware_verified=False,release=False,mode='Generated simultaneous data only',
        hashes={src.name:sha256(src.read_bytes()).hexdigest() for src in sources},
        example=trial['observations'][0]['speaker'],summary=trial['comparison'],rejections=fails,timing_trials=tests,
        reversed_interval_W=reverse['comparison']['real']['range_W'],
        quadrature_P1_W=quad['comparison']['fundamental']['range_W'],
        alias_current_THD_pct=alias_i,mismatch=mismatch['comparison'])


def main(save):
    d=check()
    for key,doc in [('template',reader.TEMPLATE),('tests',d)]:
        file=E/f'speaker-record-{key}.json'
        if save:
            if key=='template' and file.exists():require(json.loads(file.read_text())==doc,'Preserve completed templates')
            file.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
        old=json.loads(file.read_text())
        if key=='template':assert old==doc
        else:
            for a in ('hashes','rejections','timing_trials','mode','release','hardware_verified'):assert old[a]==doc[a]
            for a in ('real_W','P1_W','real_interval_W','P1_interval_W'):
                assert np.allclose(old['example'][a],doc['example'][a],rtol=1.e-10,atol=1.e-10)
    print(len(d['rejections']),'expected failures',d['timing_trials'],'delay controls',d['summary'])


if __name__=='__main__':
    if sys.argv[1:] not in (['--check'],['--write']):raise SystemExit('Use --write or --check')
    main(sys.argv[1]=='--write')
