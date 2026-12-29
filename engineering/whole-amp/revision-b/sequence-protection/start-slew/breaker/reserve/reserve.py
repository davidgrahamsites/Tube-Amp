"""Third normally off cutoff. Keep the two previously modeled stages and their failures."""
from pathlib import Path
from unittest.mock import patch
import re,sys
D=Path(__file__).resolve().parent
E=D/'evidence'
sys.path.insert(0,str(D.parent))
import return_path as returns
from paired import params,a
from arm import ramp
sp=a.sp

def branch(p):
    q=params(supply=False,oc=p.get('oc',True),ov=p.get('ov',True),prop=p.get('delay',8.055),
             link='stuck' if p.get('stuck')else 'active',cap_nF=p.get('cap',10),od=.021,
             pull_open=p.get('pull_open',False),stray_pF=p.get('stray',120),no_arm=p.get('off',False),
             boot=p.get('boot',False),ramp=p.get('ramp',0))
    if p.get('weak'):q.update(drive=9.4,vt=5.,ron=12.5,bleed_ohm=7790,sense_R=25.2)
    # Reuse the reviewed independent branch but allocate fresh devices, nodes and sources.
    nodes='seriesa seriesb seriesc input3 ref3 high3 arm3 hold oc_ref read_ref auxsource cmd3 secondary local present raw3 gate3 drain3 middles readgate valid3 weak3 watch3 AUX'.split()
    trans={k:'r4'+k for k in nodes}
    trans.update(screen='supply',supply='upstream')
    def rename(line):
        if not line or line.startswith('*'):return line
        line=re.sub(r'\b\w+\b',lambda m:trans.get(m[0],m[0]),line)
        return line if line[0]=='.' else line[0]+'4'+line[1:]
    z='\n'.join(rename(line)for line in ramp(a.branch(q),q).splitlines())
    if p.get('leak',50)!=50:z=z.replace('50u*tanh',str(p['leak'])+'u*tanh')
    if p.get('weld3'):z+='\nRjam4 upstream supply .01'
    if p.get('lost'):
        # Loss of the independent driver supply makes its output high impedance.
        z=z.replace('B4present3 r4present 0 V=1','B4present3 r4present 0 V=1-V(short)')
        z+='\nS4drop r4hold 0 short 0 CLEAR'
    if p.get('permit'):
        d=p['permit']+100
        z+=f'\nV4bad bad4 0 PWL(0 0 {d}u 0 {d+.02}u 1)\nS4bad r4hold 0 bad4 0 CLEAR'
    return z

def build(p):
    jam=p.get('weld',True)
    bus=p.get('bus',550)
    base=params(initial=p['v'],primary_blind=True,return_path=p.get('return_path','open'),
                weld=jam,aux_weld=jam,oc=False,ov=False,sensor='blind_both',supply=False,
                event='guard',stuck='both',link='stuck',bus=bus,direct=p.get('direct',True))
    with patch.object(a,'primary',returns.model):
        d=a.build(base)
    d=a.swap(d,f'Vbus supply 0 {bus}',f'Vbus upstream 0 {bus}')
    if p.get('boot'):
        d=a.swap(d,'Sfault aftercut load short 0 THROUGH','Sfault aftercut load 0 0 THROUGH')
    return a.swap(d,'.end',branch(p)+'\n.end')

