"""Place the backup series switch in the original fourteen-second supply replay."""
import sys,re,json
from unittest.mock import patch
import numpy as np
from auxiliary import g,branch,sp,E,swap
sys.path.insert(0,str(g.HERE))
import cold_start,coupled
startup=coupled.startup

def adapt(d,slow):
    # Attach the auxiliary guard to the existing screen source. Only the
    # preamp path moves to its protected output. Keep the original instruments.
    p=dict(full=True,corner=0,aux_corner=0,od=0.,limit=2.,oc=True,weak=True,
           drive=9.4,sense_R=25.2,bleed_ohm=14250,ron=12.5,vt=5.)
    if slow:p.update(cap_nF=abs(slow),gd_pF=36,bleed_ohm=7790,gate_ohm=142.5 if slow>0 else 62.)
    d=cold_start.envelope(d,p)
    d=swap(d,'Vsupply screen cb482port 0','Vsupply protected cb482port 0')
    d=swap(d,'Bdark cb482dark aftercut I=.0001*tanh(V(screen,aftercut)/.5)',
              'Bdark cb482dark aftercut I=.0001*tanh(V(protected,aftercut)/.5)')
    stage=branch(p)
    if slow==10:
        from arm import ramp
        stage=ramp(stage,dict(ramp=500,epoch=6.96))
    aux=re.sub(r'\bscreen\b','protected',stage)
    aux=re.sub(r'\bsupply\b','screen',aux)
    return swap(d,'.end',aux+'\nRsecond_pickup pre 0 1186200\n.ic V(hold)=0\n.end')

def run(line,slow,seconds):
    job=dict(line=line,step=50e-6,end=seconds)
    original=g.deck.gate
    save=sp.cmd
    analyze=startup.analyze
    notes={}
    def gate(*args,**kwargs):
        d=original(*args,**kwargs)
        notes['base_hash']=coupled.sha256(d.encode()).hexdigest()
        return adapt(d,slow)
    def capture(line):
        if line.startswith('save i(va)'):line+=' v(hold) v(lat) v(gate3) v(protected) v(read_ref) v(offset) v(auxsource) i(vsense3) v(sense)'
        return save(line)
    def analyze_extra(out,start,stop,hz):
        analyze(out,start,stop,hz)
        t=np.array(sp.vector('time'))
        def v(s):return np.array(sp.vector('v('+s+')'))
        early=t<6.96
        post=t>=7.
        on=t>=6.961
        current=np.asarray(sp.vector('i(vsense3)'))
        critical=np.argmax(v('read_ref'))
        if slow==10:
            def loss(volt,cur):
                watts=volt*cur
                return dict(peak_W=float(max(abs(watts))),energy_J=float(np.trapezoid(np.maximum(0,watts),t)))
            notes.update(arm_rise_us=500,aux_loss=loss(v('screen')-v('auxsource'),current),
                         main_loss=loss(v('protected')-v('sense'),np.asarray(sp.vector('i(vsw)'))))
        notes.update(soft_nF=slow,samples=len(t),prearm_rail_V=float(max(v('pre')[early])),
           early_gate_output_max_V=float(max(v('gate3')[early]-v('protected')[early])),
           held_V=float(min(v('hold')[on])),normal_permit_V=float(min(v('lat')[post])),
           worst_sense_time_s=float(t[critical]),worst_sense_V=float(v('read_ref')[critical]),
           active_sense_V=float(max(abs(v('read_ref')[post]))),current_A=float(max(abs(current))),
           main_sense_max_V=float(max(v('offset'))),aux_gate_V=float(max(abs(v('gate3')-v('auxsource')))),
           peak_pre_V=float(max(v('pre'))),low_drop_V=float(max(abs(v('screen')[post]-v('protected')[post]))))
    with patch.object(g.deck,'gate',gate),patch.object(sp,'cmd',capture),patch.object(startup,'analyze',analyze_extra):
        r=coupled.run(job)
    return dict(**notes,**r)
if __name__=='__main__':
    line,slow,sec=map(int,sys.argv[1:4])
    out=run(line,slow,sec)
    print({k:out.get(k) for k in ['held_V','normal_permit_V','worst_sense_V','worst_sense_time_s','peak_pre_V','pre_end_V','limits_met','aux_gate_V']})
    dest=E/f'start-{line}-{slow}-{sec}.json'
    if sys.argv[-1]=='--save':dest.write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    assert json.loads(json.dumps(out))==json.loads(dest.read_text())
