"""FB-496. Split the receiver and require a separate active permit after the pulse source."""
from pathlib import Path
import sys,math
D=Path(__file__).resolve().parent
E=D/'evidence'
sys.path.insert(0,str(D.parent/'twin'))
import twin
g=twin.g
sp=g.sp

def setting(**change):
    p=dict(event='guard',initial=267,ms=.58,phase_us=2.4,fast=True,gap=True,
           logic_us=8.055,extra=True,short_ch=True,law=1,supervisor_us=90,
           delay_us=8,force=True,failed='A',bleed='B',cap=6.8)
    return dict(p,**change)

def faulted(p,name,leg):
    return p.get(name,'') in (leg,'both')

def build(p):
    boot=p.get('event','').startswith('boot')
    params=dict(p,count=6,sensor=p.get('sensor','start' if boot or p.get('oc') else 'healthy'))
    net=twin.pair.model(params['sensor'],params)
    def swap(a,b):
        nonlocal net
        assert net.count(a)==1,a
        net=net.replace(a,b)
    if p.get('force'):
        old,=[s for s in net.splitlines() if s.startswith('Brefresh ')]
        swap(old,'Brefresh enable 0 V=V(carrier)' if p['force']!='dc' else 'Brefresh enable 0 V=1')
    if p.get('reset'):
        old,=[s for s in net.splitlines() if s.startswith('Varm ')]
        swap(old,'Varm arm 0 '+g.pw((0,1),(1,1),(1.02,0),(650,0),(650.02,1),(650.12,1),(650.14,0)))
    if p.get('clear_fault'):
        old,=[s for s in net.splitlines() if s.startswith('Vshort ')]
        swap(old,'Vshort short 0 '+g.window(100,450))
    # Supervise each local negative receiver. Require both returns while armed.
    swap('(V(neg)+5.1)','(max(V(neg),V(negb))+5.1)')
    weak=p.get('weak',False)
    v=9.4 if weak else 11
    rb=p.get('rb',4700)*(.95 if weak or p.get('minimum') else 1.05)
    vt=-4.5 if weak else -2.5
    r=p['delay_us']*1e3/math.log(2)
    netrx=['.model EXPIRE SW(Ron=1 Roff=1T Vt=.5 Vh=.000001)',
           f'.model DEPL NMOS LEVEL=1 VTO={vt} KP={1/(12*abs(vt))} LAMBDA=0']
    for letter,ns,drain in [('A','neg','drain'),('B','negb','other')]:
        n=3-int(faulted(p,'bleed',letter))
        for k in range(n):
            netrx.append(f'Rde{letter}{k} {ns} 0 {rb}')
        gate='one' if faulted(p,'stuck',letter) else '0' if faulted(p,'absent',letter) else 'lat'
        # Collapse each isolated receiver to a local source referred to its own shunt source.
        # The two returns join at the main switch. Each side has its own 94 ohm path.
        cap=p.get('cap'+letter,p['cap'])
        clamp='1T' if faulted(p,'failed',letter) else '90.93'
        netrx.append(f"""Epermit{letter} sig{letter} 0 {gate} 0 1
Rlink{letter} sig{letter} link{letter} {r}
Clink{letter} link{letter} 0 1n
Vrefresh{letter} iso{letter} 0 -{v}
Sreceive{letter} iso{letter} rect{letter} enable 0 EXPIRE
Sex{letter} rect{letter} hold{letter} link{letter} 0 EXPIRE
Rreceive{letter} hold{letter} {ns} 92
Cneg{letter} {ns} 0 {cap-.017}n
Rclamp{letter} control {drain} {clamp}
Mguard{letter} {drain} {ns} 0 0 DEPL
Cgd{letter} {drain} {ns} 17p
Cds{letter} {drain} 0 51p""")
    swap(g.receiver(params),'\n'.join(netrx))
    return net

def chosen(**params):
    p=setting(delay_us=5)
    return dict(p,**params)
def plans():
    for d in (90,100,120):
        for side,other in [('A','B'),('B','A')]:
            yield 'supervisor',chosen(supervisor_us=d,failed=side,bleed=other,force=False)
    for mode in (True,'dc'):
        for side,other in [('A','B'),('B','A')]:
            yield 'forced',chosen(force=mode,failed=side,bleed=other)
    for pair in ((3.8,3.8),(6.8,3.8),(3.8,6.8),(6.8,6.8)):
        for weak in (True,False):
            yield 'boot',chosen(event='boot',weak=weak,capA=pair[0],capB=pair[1],failed='',bleed='',short_ch=False,
                                 oc=True,corner=0,od=0.,limit=2.,force=False,ms=4 if weak and pair==(3.8,3.8)else .9,minimum=True)
    for phase in (.001,.125,.25,.375,.5,.625,.75,.875,1.,1.125,1.25,1.375,1.5,1.625,1.75,1.875,2.,2.125,2.25,2.375):
        yield 'phase',chosen(phase_us=phase)
    for law in ('fet',1,3):
        charged=chosen(event='rise',initial=285.424,ms=3.4,law=law)
        for side,other in [('A','B'),('B','A')]:
            yield 'charged',dict(charged,failed=side,bleed=other)
        yield 'charged',dict(charged,failed='',stuck='A')

    for k,q in [
        ('open_a',dict(failed='A',bleed='A')),('open_b',dict(failed='B',bleed='B')),
        ('stuck_a',dict(failed='',stuck='A')),('stuck_b',dict(failed='',stuck='B',bleed='A')),
        ('stuck_both',dict(stuck='both',failed='')),('two_open',dict(failed='both')),
        ('cross',dict(stuck='B',failed='A')),('ordinary',dict(stuck='both',failed='',force=False)),
        ('worst_dc',dict(force='dc',ns=25)),('worst_both',dict(force='dc',failed='')),
        ('restart',dict(ms=2.4,failed='',bleed='',clear_fault=True,reset=True,force=False)),
        ('no_reset',dict(ms=1.4,failed='',clear_fault=True,force=False)),
        ('pulse_reset',dict(ms=1.5,failed='',clear_fault=True,force=True))]:
        yield k,chosen(**q)
    for k in ('boot_block','boot_absent','boot_slow','absent_A','absent_B'):
        yield k,chosen(event='boot' if 'absent_'in k else k,weak=True,cap=3.8,short_ch=False,
                       absent=k[-1] if 'absent_'in k else '',bleed='',failed='',force=False,oc=True,corner=0,od=0.,ms=.78)
    for k,q in [('forced_voltage',dict(force='dc')),('blind',dict(sensor='blind_both')),
                ('lost_pickup',dict(sensor='open_A')),('both_stuck',dict(stuck='both',failed='')),
                ('both_jammed',dict(failed='both')),('charged_fine',dict(ns=25))]:
        yield k,chosen(event='rise',initial=285.424,ms=4,**q)

