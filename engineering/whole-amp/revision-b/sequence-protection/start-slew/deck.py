"""Adapt the existing isolated 550 V preamp fixture. Do not change a shared deck."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
REV=HERE.parents[1]
POWER=REV/'power'
sys.path.insert(0,str(POWER))
import switch_stress as original

START=.0001
OFF=.0201
STOP=.02035

def swap(d,old,new):
    assert d.splitlines().count(old)==1,old
    return d.replace(old+'\n',new+'\n')

def programmed(d,feed):
    d=swap(d,'RSET OUT ADJ 200','RSET OUT ADJ 232')
    d=swap(d,'RLOW ADJ 0 42200.0','RLOW ADJ 0 48890')
    assert d.count(' 74850.0\n')==4
    return d if feed==149700 else d.replace(' 74850.0\n',f' {feed/2:g}\n')

def gate(d,p,start=START,off=OFF):
    """Equivalent voltages are relative to the floating switch source."""
    V=p.get('drive',10.2)
    vt=p.get('threshold',4)
    exp=p.get('law',3)
    r=p.get('on',12.5)
    fault=p.get('fault','')
    R=p.get('rc',15000)
    C=p.get('cap',33e-9)
    sink=p.get('sink',68)
    leak=p.get('leak_uA',0)
    cmd,=[s for s in d.splitlines() if s.startswith('Vcmd ')]
    d=swap(d,cmd,f'Vcmd drive 0 PWL(0 0 {start} 0 {start+1e-8} {V} {off} {V} {off+1e-8} 0)')
    # Two series charge resistors. Two parallel reservoirs and independent fast return paths.
    lines=[f'Rch1 drive charge_mid {R}',f'Rch2 charge_mid control {R if fault!="Rshort" else .001}',
           f'Cg1 control 0 {C}',f'Cg2 control 0 {C if fault!="Copen" else 1e-15}',
           'Rbleed control 0 1meg',f'Ileak 0 control {leak}u',
           '.model DSINK D(IS=1e-9 N=1.35 RS=2 CJO=4p TT=6n)']
    for j in range(2):
        if fault=='bothOpen' or j==1 and fault=='sinkOpen':continue
        lines.extend([f'Rsink{j} control a{j} {sink}',
            f'Dfirst{j} a{j} k{j} DSINK' if not (j==1 and fault=='Dshort') else 'Rwire a1 k1 .01',
            f'Dlast{j} k{j} drive DSINK'])
    if p.get('short_exact'):
        assert 'Rwire a1 k1 .01' in lines
        lines.remove('Rwire a1 k1 .01')
        lines[lines.index('Dlast1 k1 drive DSINK')]='Dlast1 a1 drive DSINK'
    rs=p.get('deg',12)
    tail='sense' if rs else 'aftercut'
    if rs:
        lines.extend([f'Rsa sense Rmid {rs}',f'Rsb Rmid aftercut {rs if fault!="senseShort" else .001}'])
    if exp=='fet':
        # Level 1 comparison only. Set the small-VDS slope at a gate voltage of 10 V.
        lines+=['Egate gate aftercut control 0 1',f'Mcut cb482sw gate {tail} {tail} QSW',
                f'.model QSW NMOS LEVEL=1 VTO={vt} KP={1/(r*(10-vt))} LAMBDA=0']
    else:
        lines+=[f'Bcut cb482sw {tail} I=V(cb482sw,{tail})*(1e-12+min(1,max(0,(V(control)-V({tail},aftercut)-{vt})/({V}-{vt})))^{exp}/{r})']
    return swap(d,'Scut cb482sw aftercut cutcmd 0 switch_pre','\n'.join(lines))

def build(p):
    d=original.build(0,original.BA if p.get('swap') else original.AB,p.get('absent',True),
                     p.get('knee',25.4),p.get('missing',''),p.get('stray',1),
                     p.get('resistance',646),'')
    if p['kind']=='original':return d
    if p['kind']=='gate':
        # Keep the loading resistors and backup shunts. An absent reference has no active IC.
        if p.get('absent',True):
            d='\n'.join(k for k in d.splitlines() if not k.startswith(('XREF ','XREF2 ','SGREF ','SGREF2 ')))+'\n'
        d=d.replace('reltol=1e-4 abstol=1e-11 vntol=1e-7','reltol=2e-4 abstol=1e-9 vntol=1e-6 itl4=100')
    if p.get('be'):d=d.replace('maxord=2','maxord=1')
    if p.get('trap'):d=d.replace('method=gear','method=trap')
    d=programmed(d,p.get('feed',149700))
    d=swap(d,'Vbus screen 0 550',f"Vbus screen 0 {p.get('bus',550)}")
    if p['kind']=='shunt':
        d=swap(d,'.ends PREPASS','Vtrial REGIN cath 0\nDtrial OUT cath ZTRIAL\n.model ZTRIAL D(BV=15 IBV=5m RS=3 IS=1p N=2 CJO=50p)\n.ends PREPASS')
    return gate(d,p) if p['kind']=='gate' else d
