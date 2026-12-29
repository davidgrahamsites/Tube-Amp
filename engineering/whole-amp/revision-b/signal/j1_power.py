"""Calculate real power at equal J1 voltage. Compare terminal current with independent load equations."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np

import j1_source as j1
from j1_source import travel,check,fit,sf,p,direct,TRIAL,AMP,FREQ,E
from direct_feedback import ac,norton
SRC=E/'j1-source.json'
LOW=E/'cajun-travel.json'
TARGETS=((4,125,'rated'),(8,75,'rated'),(16,75,'rated'),(8,75,'nominal'),(8,75,'p30000'),(8,75,'p150000'))


def output(folder,line,tap,cap,name,ppd,theta=TRIAL):
    par=sf.front(100000,47000,100.)
    point=dict(line_V=float(line),tap=tap,pF=cap,presence=.5,load='rated',theta=theta)
    d,rx=direct.physical(folder,line,par,point)
    if name!='rated':
        assert tap==8
        d=check.speaker(d,check.MODELS[name],2.)
        card='Rvoice SPEAKER '
    else:card=f'RLOAD SPEAKER 0 {tap}'
    assert d.count(card)==1,card
    # Insert the ammeter inside the cable shunt to exclude reactive cable current.
    circuit=d.replace(card,'Vmeter SPEAKER voice_in 0\n'+card.replace('SPEAKER','voice_in'))
    f,y,drive,_,_,bridge=norton.equivalent(folder,rx,ppd)
    grid,t,op=norton.run(circuit,['mix_out','speaker','ot_4','k_a','k_b'],['vmeter'],ppd)
    assert np.array_equal(f,grid)
    adjust=drive/(1.+y*t['mix_out'])
    v=t['speaker']*adjust
    i=t['vmeter']*adjust
    target=tap if name=='rated' else fit.impedance(2j*np.pi*f,check.MODELS[name])
    band=(f>=19.)&(f<=21000.)
    err=float(max(abs((v/i/target-1.)[band])))
    assert err<2.e-4,err
    a=j1.db(f,v)
    b=j1.db(f,i)
    power=np.real(v*np.conj(i))
    assert np.min(power[band])>0
    return dict(line=line,tap=tap,pF=cap,load=name,step=ppd,measured=p.fixture_hash(circuit),
        receiver=p.fixture_hash(rx),dc=op,ratio_error=err,terminal_dB=a.tolist(),current_dB=b.tolist(),
        real_power_dB=(j1.db(f,power)/2.).tolist(),fixed_tap_dB=j1.db(f,t['ot_4']*adjust).tolist())


def combine(source,r,history):
    gain=np.array(source['low_from_jack_dB'])
    def scaled(db):return (AMP*10**((np.array(db)+gain)/20.))
    v=scaled(r['terminal_dB'])
    i=scaled(r['current_dB'])
    real=AMP**2*10**((np.array(r['real_power_dB'])+gain)/10.)
    if r['load']=='rated':
        z=r['tap']
    else:
        z=fit.impedance(2j*np.pi*FREQ,check.MODELS[r['load']])
    delta=float(max(abs(real/(v*v*np.real(1./z))-1.)))
    assert delta<.003,delta
    r.update(power_error=delta,measured_Vrms=v.tolist(),rms_A=i.tolist(),mW=(1000.*real).tolist(),
             fixed_Vrms=scaled(r['fixed_tap_dB']).tolist())
    if r['tap']==8:
        old,=[v for v in history if v['key']['model']==r['load'] and v['key']['line']==r['line']
             and v['key']['cap']==75 and v['key']['presence']==.5]
        old_db=[r['terminal_dB'][np.flatnonzero(FREQ==hz)[0]] for hz in travel.FREQ]
        r['comparison_dB']=float(max(abs(np.array(old_db)-old['gain_dB'])))
        assert r['comparison_dB']<.007,r['comparison_dB']
    if r['load']!='rated':
        x=np.array([travel.scale(h,check.MODELS[r['load']])['linear_mm_per_Vrms'] for h in FREQ])
        r['free_air_mm']=(v*x).tolist()
    print(r['line'],r['load'],r['tap'],r['step'],round(real[FREQ==1000][0]*1e3,4),delta,flush=True)
    return r

def main(folder):
    doc=json.loads(SRC.read_text())
    assert doc['frequency_Hz']==FREQ.tolist() and len(doc['rows'])==7
    old=json.loads(LOW.read_text())['rows']
    assert len(old)==504
    rows=[]
    for front in doc['rows']:
        for spec in TARGETS:
            z=output(folder,front['line'],*spec,480)
            rows.append(combine(front,z,old))
    fine=[]
    for i,spec in enumerate(TARGETS):
        front=doc['finer']
        z=combine(front,output(folder,front['line'],*spec,960),old)
        changes=10*np.log10(np.array(z['mW'])/rows[i]['mW'])
        fine.append(dict(record=z,max_step_dB=float(max(abs(changes)))))
    paths=[Path(__file__),SRC,LOW]+[Path(m.__file__) for m in (j1,travel,check,fit,direct,norton,ac)]
    receipt=dict(hardware_verified=False,release=False,rows=rows,fine=fine,
        hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in paths},frequency_Hz=FREQ.tolist(),
        input_Vrms=AMP,knobs=TRIAL,scope='Each note by itself. Full clean volume. Tone and Presence at electrical midpoint. Same measured jack RMS. Current sensed inside the 2 nF cable on all driver trials. Matched resistors have no cable. Single transformer fit at each tap. No clipping, magnetic saturation, heat, enclosure or large excursion modeling.')
    (E/'j1-power.json').write_text(json.dumps(receipt,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':main(Path(sys.argv[1]))
