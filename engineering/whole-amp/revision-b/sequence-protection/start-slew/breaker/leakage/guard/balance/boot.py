"""Replay the complete 14 s supply and exercise the pilot during the last 160 µs in the refined trial."""
from pilot import sp,a,probe_nodes,E,patch,np
import json,sys,re
import cold,transfer,ramp
TIME=13.998
def insert(raw,config,boot=False):
    d=transfer.gated(raw,config,boot)
    if not boot:return d
    d=re.sub(r'(?m)^([CVBR]4(?:gd3|sense3|feed3|leak3|open3) .*)$',lambda m:re.sub(r'\bscreen\b','upstream',m[0]),d)
    assert 'V4sense3 upstream r4drain3' in d and 'C4gd3 r4gate3 upstream' in d
    if config['switch']=='pre':
        # Cold sequence before enabling high-frequency sampling. No new detector credit.
        return a.swap(d,'.end','Rbypass screen upstream 0.30\n.end')
    probe=probe_nodes(dict(config,switch="pulse") if config["switch"] in ("fine","series","return","mirror","uniform","smooth","phase","delay","align","kcl") else config).replace('sourcepilot','screen')
    probe=probe.replace(' 4.0u 50n',' 13.998004 50n').replace(' 14.0u 50n',' 13.998014 50n')
    assert '13.998004' in probe and '13.998014' in probe
    probe=ramp.smooth(probe)
    probe+='\nVresolution markpilot 0 PULSE(0 1 13.9979813 100n 100n 100n 400n)'
    if config['switch'] in ('fine','series','return','mirror','uniform','smooth','phase','delay','align','kcl'):
        probe+='\n.options bypass=0 chgtol=1e-13'
        probe=probe.replace('13.9979813 100n 100n 100n 400n','13.997991 280n 280n 260n 1050n')
        probe=probe.replace('13.997991','13.999831').replace('13.998004','13.999844').replace('13.998014','13.999854')
        probe=probe.replace('Vtripref pthreshold 0 0.021','Btripref pthreshold 0 V=max(.010,V(memoryp)*.035)')
        assert 'Btripref pthreshold' in probe
    if config['switch'] in ('return','mirror','uniform'):
        for k in ('K','R'):
            original=f'B_{k} {k} A I=-I(E_{k})'
            assert original in d
            d=d.replace(original,f'F_{k} {k} A E_{k} -1')
    if config['switch'] in ('mirror','uniform'):
        for k in ('K','R'):
            one=f'E_{k} {k}C 0 {k} A 1'
            two=f'F_{k} {k} A E_{k} -1'
            assert one in d and two in d
            d=d.replace(one,f'E_{k} {k} A {k}C 0 1').replace(two,f'F_{k} {k}C 0 E_{k} -1')
    if config['switch']=='uniform':
        probe=probe.replace('bypass=0 chgtol=1e-13','reltol=.0003 abstol=1n vntol=5u gmin=1e-9')
    if config['switch'] in ('smooth','phase','delay','align','kcl'):
        # Give the bypass and buffer continuous first derivatives at the gate edges.
        probe=probe.replace('V(bypass)','(V(bypass)*V(bypass)*(3-2*V(bypass)))')
        probe=probe.replace('13.999844 700n 700n 17u','13.9998475 400n 400n 18.5u')
        probe=probe.replace('13.999831 280n 280n 260n 1050n','13.999835 200n 200n 200n 800n')
        probe=probe.replace('Btrack pbuf memoryp I=','Vsampp trackp 0 PULSE(1 0 13.999844 50n 50n 17u 40u)\nBtrack pbuf memoryp I=')
        probe='\n'.join(row.replace('V(bypass)','V(trackp)')if row.startswith('Btrack ')else row for row in probe.splitlines())
        assert '13.9998475' in probe
    if config['switch'] in ('phase','delay','align'):
        # Move only the first clock phase. Keep four full pulse and return windows in the last 160 us.
        dt={'phase':-3.0,'delay':1.29,'align':-1.37}[config['switch']]
        for old in ('13.9998475','13.999844','13.999854'):
            probe=probe.replace(old,format(float(old)+dt*1e-6,'.9f'))
    if config['switch']=='kcl':
        # Keep all startup and dropout limits. Eliminate only the adjust-node term.
        # RSET and RLOW still draw their physical currents. The adj node has no other loads.
        assert 'RSET OUT ADJ 232' in d and 'RLOW ADJ 0 48890' in d
        assert 'BIPROG REGIN ADJ I=5e-05*max(0,min(1,V(REGIN,OUT)/3))' in d
        original='(1.25-V(OUT,ADJ))*1000'
        assert d.count(original)==1
        d=d.replace(original,'(1.25-(232/49122)*(V(OUT)-48890*5e-05*max(0,min(1,V(REGIN,OUT)/3))))*1000')
    if config['switch']=='series':
        line=next(x for x in probe.splitlines() if x.startswith('Bpilot screen upstream '))
        rhs=line.split('I=V(screen,upstream)/')[1]
        # Identical two-port relation as a series voltage drop. Use a current probe.
        probe=probe.replace(line,'Vinputpilot screen stepin 0\nBpulseR stepin upstream V=i(Vinputpilot)*'+rhs)
        probe=probe.replace('bypass=0 chgtol=1e-13','bypass=0 chgtol=1e-13 gmin=1e-10')
    return a.swap(d,'.end',probe+'\n.end')

def simulate(line,r,method,mode):
    command=sp.cmd
    analyzer=cold.startup501.mains.startup.analyze
    extra={}
    def save(s):
        if mode!='pre' and s.startswith('save i(va)'):s+=' v(difference) v(pwindow) v(confirm) v(upstream) v(xpre.regin) v(front)'
        val=command(s)
        if s.startswith('tran '):
            print("last times", list(map(float,sp.vector("time")[-6:])),flush=True)
        return val
    def measure(out,start,stop,hz):
        analyzer(out,start,stop,hz)
        if mode=='pre':return
        t=np.asarray(sp.vector('time'))
        def v(node):return np.asarray(sp.vector('v('+node+')'))
        final=t>=(13.99984 if mode in ('fine','series','return','mirror','uniform','smooth','phase','delay','align','kcl') else TIME)
        prior=(t>=TIME-.002)&(t<TIME)
        select=final&(v('pwindow')>.5)
        extra.update(max_signal_V=max(v('difference')[select]),samples_window=int(select.sum()),
                     max_dt=max(np.diff(t[final])),peak_confirm=max(v('confirm')[final]),
                     min_regulator_V=min((v('xpre.regin')-v('pre'))[final]),
                     pulse_shunt_V=max(v('front')[final]),pilot_V=max(abs(v('screen')[final]-v('upstream')[final])),
                     prior_pp_V=np.ptp(v('pre')[prior]),pilot_pp_V=np.ptp(v('pre')[final]))
    p=dict(hot=True,tau=23,edge=.33,method=method,switch=mode,rs=105,ron=.3,trip=.021)
    with patch.object(cold,'insert',insert),patch.object(sp,'cmd',save),patch.object(cold.startup501.mains.startup,'analyze',measure):
        data=cold.run(line,r,p)
    return dict(data,**extra)
if __name__=='__main__':
    v,r,m=map(int,sys.argv[1:4])
    mode=sys.argv[4]
    x=simulate(v,r,m,mode)
    print({k:x.get(k)for k in ['limits_met','third_held_V','pre_end_V','max_signal_V','max_dt','pilot_pp_V','pilot_V','min_regulator_V']},flush=True)
    path=E/f'boot-{v}-{r}-{mode}.json'
    if '--save' in sys.argv:path.write_text(json.dumps(x,indent=1,allow_nan=False)+'\n')
    assert x==json.loads(path.read_text())
