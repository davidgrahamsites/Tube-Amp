"""Check real speaker power against continuous-time phasors and a nonperiodic current."""
from hashlib import sha256
from pathlib import Path
import json
import numpy as np
import speaker_power as meter

E=Path(__file__).resolve().parents[1]/'evidence'
LOAD=E/'cajun-loads.json'
END=.25
BL=11.8
PPC=(256,512,1024)


def fixture(driver,load,mode):
    # Use complex exponentials including their conjugates. Set the origin at the end.
    poles=[]
    current=[]
    for h,amps,phase in [(1,1.5,.3),(2,.06,-.7),(3,.03,.6)]:
        if h>1 and mode=='tone':continue
        j=2j*np.pi*1000.*h
        a=amps/np.sqrt(2)*np.exp(1j*phase)
        poles.extend([j,-j])
        current.extend([a,a.conjugate()])
    if mode=='changing':
        poles.append(26.)
        current.append(.65)
    p=np.array(poles)
    i=np.array(current)
    r,l,c=(driver[k] for k in ('Rm_ohm','Lm_H','Cm_F'))
    moving=i*(p*l)/(1+p*l/r+p*p*l*c)
    shaft=moving/(p*l)
    nodes={'moving':moving,'meter_motion':shaft}
    left=moving
    for n,q in enumerate(load['branches']):
        a=p*q['L_H']
        left=left+i*a*q['R_ohm']/(q['R_ohm']+a)
        nodes['coil_'+str(n)]=left
    nodes['speaker']=left+i*driver['Re_ohm']
    return p,i,nodes


def exact(p,i,nodes,stop):
    # Integrate products of complex exponentials directly, including all cross terms.
    kernel=np.ones((len(p),len(p)),dtype=complex)
    a=p[:,None]+p[None,:]
    k=a!=0
    kernel[k]=np.exp(a[k]*(stop-END))*-np.expm1(-.1*a[k])/(.1*a[k])
    def pair(x,y):
        q=x@kernel@y
        assert abs(q.imag)<1.e-9
        return float(q.real)
    u=nodes['speaker']
    result=dict(real_W=pair(u,i),current_Arms=pair(i,i)**.5,voltage_Vrms=pair(u,u)**.5)
    if not np.any(p.real):
        result['fundamental_W']=float((2*u[0]*i[0].conjugate()).real)
        result['peak_current_coeff_A']=float(2*abs(i[0]))
        result['current_THD_pct']=float(100*np.linalg.norm(i[2::2])/abs(i[0]))
        result['voltage_THD_pct']=float(100*np.linalg.norm(u[2::2])/abs(u[0]))
        result['impedance_ohm']=[float((u[0]/i[0]).real),float((u[0]/i[0]).imag)]
    return result


def trial(driver,load,mode):
    p,i,signals=fixture(driver,load,mode)
    gold=[exact(p,i,signals,end) for end in (END-.1,END)]
    runs=[]
    for n in PPC:
        t=np.linspace(0,END,int(END*1000*n)+1)
        # Preserve endpoints. Perturb spacing in the changing case to exercise interpolation.
        if mode=='changing':t[1:-1]+=.21*np.sin(np.arange(1,len(t)-1)*.37)/(1000*n)
        basis=np.exp(p[:,None]*(t-END))
        data={k:(v@basis).real.copy() for k,v in signals.items()}
        result=meter.windows(t,data,END,load,driver,BL)
        records=[]
        for ref,row in zip(gold,result,strict=True):
            errors={k:row[k]-ref[k] for k in ref if k in row}
            if mode!='changing':
                assert row['relative_Z_error']<1.e-10
                assert abs(errors['current_THD_pct'])<.004
                assert abs(errors['voltage_THD_pct'])<.004
            if mode=='tone':
                predicted=2*abs(signals['meter_motion'][0])*driver['Lm_H']*1000/BL
                assert abs(row['peak_linear_mm']/predicted-1)<1.e-4
            if mode=='changing' and n==1024:
                assert abs(row['stored_rate_W'])>.0001
                assert abs(row['residual_W'])<abs(row['stored_rate_W'])*.001
            records.append(dict(error=errors,residual_W=row['residual_W'],energy_rate_W=row['stored_rate_W'],
                    omitted_storage_error_W=row['residual_W']+row['stored_rate_W'],
                    measured_W=row['real_W'],apparent_VA=row['apparent_VA'],measured_mm=row['peak_linear_mm']))
        runs.append(dict(points_per_cycle=n,records=records))
        if n==256:
            swapped=dict(data,coil_4=2*data['speaker']-data['coil_4'])
            try:meter.windows(t,swapped,END,load,driver,BL)
            except AssertionError:pass
            else:raise AssertionError('Reversed terminal current passed')
    e=[max(abs(r['error']['real_W']) for r in row['records']) for row in runs]
    assert e[0]/e[1]>3.8 and e[1]/e[2]>3.8 and e[-1]<.00025
    return dict(mode=mode,reference=gold,run=runs,reversed_rejected=True,max_power_errors_W=e)


def main():
    data=json.loads(LOAD.read_text())
    model,=[q for q in data['models'] if q['name']=='p30000']
    rows=[trial(data['driver'],model,k) for k in ('tone','harmonics','changing')]
    sources=[Path(__file__),Path(meter.__file__),LOAD]
    r=dict(release=False,hardware_verified=False,rows=rows,hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in sources},
        scope='Generated current only. 1.5 A rms at 1 kHz. Add 60 mA at 2 kHz and 30 mA at 3 kHz. Add a growing exponential of 0.65 A at the endpoint in the final test. Evaluate closed-form time integrals independently of sample spacing. The force factor of 11.8 N/A is a model input. No amplifier, loudspeaker, sound or measuring equipment is involved.')
    (E/'speaker-reference.json').write_text(json.dumps(r,allow_nan=False,indent=1)+'\n')
    for q in rows:print(q['mode'],q['reference'][-1],q['max_power_errors_W'],q['run'][-1]['records'][-1])


if __name__=='__main__':main()
