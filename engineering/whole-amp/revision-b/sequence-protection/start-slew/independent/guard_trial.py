"""New private transient fixtures. Preserve the existing detector and cutoff equations."""
from pathlib import Path
from itertools import product
import json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import deck
import trip
import isolated
E=HERE/'evidence'
SIM=HERE.parents[3]/'simulation'
sp=trip.sp

def read(path):return json.loads(path.read_text())
CUT=read(SIM/'preamp-cut-driver.json')
RUN=read(SIM/'preamp-run-permit.json')

def corners():
    for eh,el,ev,os,leak in product((-.0035,.0035),(-.0035,.0035),(-.002,.002),
                                    (-.010,.010),(-100e-9,100e-9)):
        hi=294e3*4*(1+eh)
        lo=10.2e3*(1+el)
        ref=2.5*(1+ev)+os
        gain=1+hi/lo
        v=ref*gain+leak*hi
        yield dict(hi=hi,lo=lo,ref=ref,leak=leak,static=v,full=v+.020*gain,ready=v+.021*gain)
CORNERS=sorted(corners(),key=lambda x:x['static'])

def pw(*events):
    return 'PWL('+' '.join(f'{t}u {v}'for t,v in events)+')'
def window(start,end):
    return pw((0,0),(start,0),(start+.02,1),(end,1),(end+.02,0))

def switch(p,base):
    cfg=dict(isolated.FAST,law=p.get('law','fet'),cap=39.6e-9,fault='bothOpen')
    d=deck.gate(base,cfg)
    if cfg['law']!='fet':
        src,=[s for s in d.splitlines() if s.startswith('Bcut ')]
        d=deck.swap(d,src,'Edrop gate_offset 0 sense aftercut 1\n'+src.replace('V(sense,aftercut)','V(gate_offset)'))
    cmd,=[s for s in d.splitlines() if s.startswith('Vcmd ')]
    if p.get('extra'):
        d=deck.swap(d,'Cg1 control 0 3.96e-08','Cg1 control 0 3.96e-08\nCextra control 0 1.82n')
    if p.get('short_ch'):
        d=deck.swap(d,'Rch2 charge_mid control 14250','Rch2 charge_mid control .001')
    if p.get('drive_open'):
        cmdnew='Vcmd supplygate 0 11\nSdrv supplygate drive gatepower 0 primary\n.model primary SW(Ron=.05 Roff=1T Vt=.5 Vh=.01)'
    else:cmdnew='Vcmd drive 0 11'
    return deck.swap(d,cmd,cmdnew)

def detector(p,rail='pre'):
    c=CORNERS[p.get('corner',31)]
    high=c['hi'] if not p.get('pickup_open') else 1e14
    ref=c['ref']+p.get('od',.020)
    return f"""Rhi {rail} detect {high}
Rlo detect 0 {c['lo']}
Ileakage detect 0 {c['leak']}
Cdetect detect 0 25p
Vref reference 0 {ref}"""

def controller(p,full=False):
    """Separate permit latch, nonconductive carrier abstraction and passive return."""
    event=p.get('event','rise')
    cold=event in ('boot','boot_block','boot_absent','boot_slow')
    pulse=pw((0,0),(100,0),(100.02,1),(100.10,1),(100.12,0)) if cold else pw((0,1),(1,1),(1.02,0))
    if event=='boot_absent':pulse='0'
    if event in ('raw_arm','edge_arm'):
        pulse='1'
    if event=='arm_fault':pulse=pw((0,1),(10,1),(10.02,0),(300,0),(300.02,1),(300.12,1),(300.14,0))
    if full:pulse='PWL(0 0 6.9998 0 6.999801 1 6.999811 1 6.999812 0)'
    kill='0';block='0';gate='1'
    if event=='transient_loss':block=window(100,103)
    if event=='boot_block':kill=window(0,150)
    if event in ('primary','guard','logic','command_loss','command_return','hot_loss'):
        at=100+p.get('supervisor_us',100)
        if event=='primary':
            gate=pw((0,1),(100,1),(100.02,0),(500,0),(500.02,1))
        if event in ('guard','primary','logic','hot_loss'):kill=window(at,500)
        if event in ('logic','command_loss','command_return'):
            block=window(100,500 if event!='command_loss' else 1e7)
    delay=p.get('logic_us',5.055)
    # Comparator and interconnect allocation. RC crossing at 50% represents the delay.
    import math
    r=delay*1e-6/(1e-9*math.log(2))
    clock='1' if full else f"PULSE(1 0 {p.get('phase_us',1.8)}u 10n 10n 2u 4u)"
    if event in ('raw_arm','edge_arm'):kill=window(100,400)
    if event=='carrier_stuck':
        clock='1'
    if event=='pulse_forced':kill='0'
    if p.get('fast'):clock=f"PULSE(1 0 {p.get('phase_us',1.2)}u 10n 10n 1.25u 2.5u)"
    if event=='boot_slow':clock='PULSE(1 0 0.4u 10n 10n 4u 6u)'
    # An open return line is pulled to the fault state in this trial.
    use_current=p.get('oc',False)
    veto=(f"Esense offset 0 sense aftercut 1\nVlimit threshold 0 {p.get('limit',2.18)}\n"
          f"Soc lat 0 offset threshold OVSW") if use_current else ''
    watch='Swatch lat 0 watch 0 CLEAR' if p.get('watch',True) else ''
    if p.get('gap'):
        watch+="""
Sbeat one stored enable 0 BEAT
.model BEAT SW(Ron=12 Roff=1T Vt=.5 Vh=.001)
Rbeat stored 0 2600
Cbeat stored 0 1n
Rqual logic qualified 11600
Cqual qualified 0 1n
Bexpired expired 0 V=min(V(qualified),max(1-V(stored),V(missing)))
Sexpired lat 0 expired 0 CLEAR"""
    arm_source='Varm arm 0 '+pulse
    if event=='edge_arm':arm_source='Varm arm 0 PWL(0 1 1u 1 1.02u 0)'
    return f"""Vone one 0 1
{arm_source}
Vbad bad 0 {kill}
Vblock block 0 {block}
Vprimary gatepower 0 {gate}
Sset one lat arm 0 SETSW
Skeep one lat lat 0 SETSW
Roff lat 0 10meg
Clat lat 0 100p
Sover lat 0 detect reference OVSW
Sbad lat 0 bad 0 CLEAR
.model SETSW SW(Ron=100 Roff=1T Vt=.5 Vh=.05)
.model OVSW SW(Ron=1 Roff=1T Vt=0 Vh=.000001)
.model CLEAR SW(Ron=1 Roff=1T Vt=.5 Vh=.001)
Ebuffer qbuf 0 lat 0 1
Rlogic qbuf logic {r}
Clogic logic 0 1n
Vclock carrier 0 {clock}
Brefresh enable 0 V={"V(carrier)" if event=="pulse_forced" else "min(V(logic),min(1-V(block),V(carrier)))"}
Bmissing missing 0 V=min(V(logic),max(0,min(1,(V(neg)+5.1)*10)))
Rwatch missing watch 14427
Cwatch watch 0 1n
{watch}
{veto}"""

def receiver(p,full=False):
    # Rectified pulse boundary. Local voltages are relative to the floating feed return.
    weak=p.get('weak',False)
    v=9.4 if weak else 11.
    count=2 if p.get('old') else p.get('count',4)
    bleed=(3600 if count==2 else p.get('rb',4700))*(.95 if weak or p.get('minimum') else 1.05)
    bleeds='\n'.join(f"Rde{i} neg 0 {bleed}" for i in range(count-int(p.get('bleed_open',False))))
    hold=p.get('hold',3.8e-9 if weak else 6.8e-9)
    vt=-4.5 if weak else -2.5
    ron=12
    kill='1T' if p.get('stuck_open') else '90.93'
    return f"""Vrefresh iso 0 -{v}
Sreceive iso rect enable 0 RX
.model RX SW(Ron=1 Roff=1T Vt=.5 Vh=.001)
Rreceive rect neg 46
Cneg neg 0 {hold}
{bleeds}
Rclamp control drain {kill}
Mguard drain neg 0 0 DEPL
.model DEPL NMOS LEVEL=1 VTO={vt} KP={1/(ron*abs(vt))} LAMBDA=0"""

def build(p):
    rising=p.get('event','rise') in ('rise','carrier_stuck','pulse_forced','forced','hot_loss','guard','primary','logic','command_loss','command_return','transient_loss')
    fault=window(p.get('fault_us',100),1e7) if rising else '0'
    cap=p.get('cap_u',45)
    v0=p.get('initial',285.424)
    return switch(p,f"""Independent dropout trial
.options reltol=1e-6 abstol=1e-9 vntol=1e-6 itl4=150 method=gear maxord=2
Vbus screen 0 {p.get('bus',550)}
Vsw screen cb482sw 0
Vcmd cutcmd 0 0
Scut cb482sw aftercut cutcmd 0 switch_pre
Cstray screen aftercut 1n
Bdark screen aftercut I=.0001*tanh(V(screen,aftercut)/.5)
Vshort short 0 {fault}
Sfault aftercut load short 0 THROUGH
.model THROUGH SW(Ron=.01 Roff=1T Vt=.5 Vh=.01)
Rfeed load pre 646
Cpre pre 0 {cap}u
Rpreload pre 0 111k
.ic V(pre)={v0}
{detector(p)}
{controller(p)}
{receiver(p)}
.end
""")
