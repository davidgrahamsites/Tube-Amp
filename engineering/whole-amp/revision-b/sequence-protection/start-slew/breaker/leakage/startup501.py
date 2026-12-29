"""Verify normal turn-on, screen choke current and preamp rail with the added path."""
from feed import a,sp,add,D,E,reserve
from unittest.mock import patch
import installed,mains
import json,re,sys,numpy as np

def deck(raw,slow,r,full):
    d=installed.final(raw,slow)
    d=a.swap(d,'Rch main choke 75',f'Rch main choke {r}')
    if not full:return d
    # Keep the load side of the zero-volt meter as the shunt reference.
    d=re.sub(r'^Rreturn[AB] port 0 .*\n','',d,flags=re.M)
    d=a.swap(d,'Xpre port pre PREPASS','Xpre feedpre pre PREPASS')
    block=add('Trial\n.end\n','feedpre',dict(short='A',low=True,clamp=True,catch_uA=50)).splitlines()[1:-1]
    extra=re.sub(r'\baftercut\b','port','\n'.join(block))
    # Place the third device ahead of the other two. Log each gate separately.
    i=d.index('RHA0 pre seriesa')
    rest=re.sub(r'\bscreen\b','mid4',d[i:])
    d=d[:i]+rest
    q=reserve.branch(dict(boot=True,weak=True,ramp=500))
    q=re.sub(r'\bupstream\b','screen',q)
    q=re.sub(r'\bsupply\b','mid4',q)
    q=re.sub(r'^V4edge3 .*$', 'V4edge3 r4arm3 0 PWL(0 0 6.92 0 6.920001 1 6.920011 1 6.920012 0)',q,flags=re.M)
    assert 'time-5e-06' in q and '6.920001' in q
    q=q.replace('time-5e-06','time-6.92')
    d=a.swap(d,'.end',extra+'\n'+q+'\n.ic V(r4hold)=0\n.end')

    if full==2:
        from gate import replace_gate
        d=replace_gate(d,361.5)
        d=a.swap(d,'V4limit3 r4oc_ref 0 2.18','V4limit3 r4oc_ref 0 1.0')
    return d

def run(line,r,full):
    cmd=sp.cmd
    analyze=mains.startup.analyze
    notes={}
    def save(line):
        if line.startswith('save i(va)'):
            line+=' v(main) v(choke)'
            if full:line+=' v(r4hold) v(r4read_ref) v(mid4) v(port) v(feedpre) v(r4gate3) v(r4auxsource) i(v4sense3)'
        return cmd(line)
    def report(out,start,stop,hz):
        analyze(out,start,stop,hz)
        t=np.asarray(sp.vector('time'))
        def v(n):return np.asarray(sp.vector('v('+n+')'))
        i=(v('main')-v('choke'))/r
        end=t>=13.8
        def mean(y):return float(np.trapezoid(y[end],t[end])/(t[-1]-t[end][0]))
        notes.update(DCR_ohm=r,last_200ms_A=mean(i),rms_A=mean(i*i)**.5,winding_W=mean(i*i)*r,
                     max_A=max(abs(i)),last_peak_A=max(abs(i[end])),peak_to_ground_V=max(max(abs(v('main'))),max(abs(v('screen')))),
                     terminal_V=max(abs(v('main')-v('screen'))),ideal_L_V=max(abs(v('choke')-v('screen'))),
                     above_150mA_s=float(np.trapezoid((abs(i)>.15).astype(float),t)),peak_at_s=t[np.argmax(abs(i))],
                     peak_before_arm=bool(t[np.argmax(abs(i))]<6.92))
        if full:
            for name, node, chan in [('reserve_loss', 'screen', 'i(v4sense3)'),('aux_loss','mid4','i(vsense3)')]:
                volts=v(node)-v('r4auxsource' if name=='reserve_loss' else 'auxsource')
                power=volts*np.asarray(sp.vector(chan))
                notes[name]=dict(peak_W=max(abs(power)),energy_J=float(np.trapezoid(np.maximum(0,power),t)))
        if full:notes.update(third_held_V=min(v('r4hold')[t>6.923]),third_sense_V=max(v('r4read_ref')),
                 third_vgs_V=max(abs(v('r4gate3')-v('r4auxsource'))),diodes_drop_V=mean(v('port')-v('feedpre')))
    with patch.object(mains,'adapt',lambda raw,slow:deck(raw,slow,r,full)),patch.object(sp,'cmd',save),patch.object(mains.startup,'analyze',report):
        result=mains.run(line,10,14)
    return dict(result,**notes)

if __name__=='__main__':
    line,r,full=map(int,sys.argv[1:4])
    result=run(line,r,full)
    print(line,r,full,*(result.get(k)for k in ['held_V','normal_permit_V','third_held_V','pre_end_V','limits_met','rms_A','winding_W','max_A','peak_to_ground_V']),flush=True)
    path=E/f'start-{line}-{r}-{full}.json'
    if sys.argv[-1]=='--save':path.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    assert result==json.loads(path.read_text())
