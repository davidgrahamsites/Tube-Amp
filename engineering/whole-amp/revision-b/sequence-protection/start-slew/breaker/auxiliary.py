"""Private upstream disconnect model. Keep the earlier twin circuit intact."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
sys.path.insert(0,str(HERE.parent/'independent/twin'))
import twin
g=twin.g
sp=twin.sp
swap=g.deck.swap

def primary(p):
    cfg=dict(count=7,fast=True,gap=True,logic_us=8.055,extra=True,short_ch=True,
             bleed_open=True,added_nF=6.8,law=p.get('law',1),initial=p.get('initial',285.424),
             supervisor_us=p.get('monitor',90),phase_us=p.get('phase',2.4),
             failed=p.get('fail','both'),event=p.get('event','rise'),
             sensor=p.get('sensor','healthy'),bus=p.get('bus',550),cap_u=p.get('uf',45))
    d=twin.build(cfg)
    if p.get('weld'):
        d=swap(d,'.end','Rjam screen aftercut .010\n.end')
    if p.get('frozen'):
        d=swap(d,'Vone one 0 1','Vone one 0 1\nVstuck lat 0 1')
    return d

def branch(p):
    # No operating credit for transformer power during shutdown.
    oc=p.get('oc',True)
    ov=p.get('ov',True)
    c=g.CORNERS[p.get('aux_corner',31)]
    rg=p.get('gate_ohm',62.)
    b=p.get('bleed_ohm',15750.)
    vt=p.get('vt',3.)
    r=p.get('ron',4.2)
    drive=p.get('drive',11.)
    aperture=p.get('prop',8.055)
    cap=p.get('cap_nF',2.5)
    link=p.get('link','active')
    sense=p.get('sense_R',22.8)
    limit=p.get('limit',2.18)
    reset='Sauxbad hold 0 bad 0 CLEAR' if p.get('supply',True) else ''
    if p.get('lost'):reset+='\nSlinkloss hold 0 short 0 CLEAR'
    veto='Sauxoc hold 0 read_ref oc_ref OVSW' if oc else ''
    armed='PWL(0 0 5u 0 5.01u 1 5.5u 1 5.51u 0)' if p.get('boot') else 'PWL(0 1 1u 1 1.01u 0)'
    # 50% logic transition is delayed by aperture microseconds.
    control='1' if link=='stuck' else 'v(secondary)'
    path='1' if link!='float' else '1-V(short)'
    if p.get('no_arm'):armed='0'
    if p.get('full'):armed='PWL(0 0 6.96 0 6.960001 1 6.960011 1 6.960012 0)'
    if p.get('restore'):path='1-V(linkout)'
    if p.get('off'):path='0'
    lines=f"""* The second divider uses separate wires to the protected rail.
RHA0 pre seriesa {c['hi']/4}
RHA1 seriesa seriesb {c['hi']/4}
RHA2 seriesb seriesc {c['hi']/4}
RHA3 seriesc input3 {c['hi']/4}
RLA input3 0 {c['lo']}
Iinput3 input3 0 {c['leak']}
Csense3 input3 0 25p
Vthreshold3 ref3 0 {c['ref']+p.get('od',.020)}
Vbias3 high3 0 1
Vedge3 arm3 0 {armed}
Sset3 high3 hold arm3 0 SETSW
Skeep3 high3 hold hold 0 SETSW
Rmemory hold 0 10meg
Cmemory hold 0 100p
{reset}
{veto}
Vlimit3 oc_ref 0 {limit}
Eoc3 read_ref 0 auxsource screen 1
Ecommand cmd3 0 hold 0 1
Rlink3 cmd3 secondary {aperture*1e3/.6931471805599453}
Clink3 secondary 0 1n
Bdrive3 local screen V={drive}*u(({control})-.5)
Bpresent3 present 0 V={path}
Sdrive3 local raw3 present 0 CLEAR
Rfloat raw3 screen 1T
Rgate3 raw3 gate3 {rg}
Rpull31 gate3 screen {b}
Rpull32 gate3 screen {1e14 if p.get('pull_open') else b}
Cgs3 gate3 auxsource {cap}n
Cgd3 gate3 supply {p.get('gd_pF',18)}p
Vsense3 supply drain3 0
Maux drain3 gate3 auxsource auxsource AUX
.model AUX NMOS LEVEL=1 VTO={vt} KP={1/(r*(10-vt))} LAMBDA=0
Rs3a auxsource middles {sense/2}
Rs3b middles screen {sense/2}
Cfeed3 supply screen {p.get('stray_pF',120)}p
Bleak3 supply screen I=50u*tanh(V(supply,screen)/.5)
Ropen3 supply screen 1T
"""
    if p.get('watch',True):
        # Compare local gate drive with a 6 V floor. Monitor after settling.
        lines+='''Eread3 readgate 0 gate3 screen 1
Rblank3 cmd3 valid3 28854
Cblank3 valid3 0 1n
Bweak3 weak3 0 V=min(V(valid3),max(0,min(1,6.5-V(readgate))))
Rwatch3 weak3 watch3 7214
Cwatch3 watch3 0 1n
Slost3 hold 0 watch3 0 CLEAR
'''
    if p.get('restore'):lines+='Vlinkout linkout 0 PWL(0 0 100u 0 100.01u 1 400u 1 400.01u 0)\n'
    if ov:lines+='Sauxov hold 0 input3 ref3 OVSW\n'
    if p.get('aux_weld'):lines+='Rstuck3 supply screen .01\n'
    return lines.rstrip()

def build(p):
    d=primary(p)
    # Source continuation can silently scale the preset reservoir. Use the
    # direct operating point on cases where the default solve scaled it.
    if p.get('direct'):
        d=swap(d,'.end','.options gminsteps=0 srcsteps=0\n.end')
    d=swap(d,'Vbus screen 0 '+str(p.get('bus',550)),'Vbus supply 0 '+str(p.get('bus',550)))
    return swap(d,'.end',branch(p)+'\n.end')
