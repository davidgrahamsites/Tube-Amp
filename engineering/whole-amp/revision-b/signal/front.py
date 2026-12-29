"""Derive the clean and drive circuit up to the loaded return buffer. No board edits."""
from hashlib import sha256
from pathlib import Path
import sys
import json
import re
import numpy as np
import panel
import cable_loading as cables
from fixture import numeric

sp=cables.sp
OUT=panel.REV/'evidence'
RAW=panel.HI/'results/cable-loading.json'
ARCHIVE=json.loads(RAW.read_text())
POTS=cables.POTS

def toneblock(d,version):
    if version=='native':
        return d.replace('R5 tone_feed ','R5 CL_P1 ').replace('C2 tone_feed ','C2 CL_P1 ')
    if version=='old':
        return d+'Cblock CL_P1 tone_feed 680n\nRreturn tone_feed 0 10meg\n'
    assert version=='dual220'
    return d+"""CblockA CL_P1 grade_half 220n
CblockB grade_half tone_feed 220n
Rgrade1 CL_P1 grade_a 11meg
Rgrade2 grade_a grade_half 11meg
Rgrade3 grade_half grade_b 11meg
Rgrade4 grade_b 0 11meg
Cgrade grade_half 0 10p
Rreturn tone_feed 0 10meg
"""


def base(folder):
    d=(folder/'warm-108.cir').read_text()
    pre=d[d.index('RSOURCE '):d.index('R24 MIX_OUT ')]
    aux=d[d.index('Cloop_901 '):d.index('D601 SEND_IN ')]
    op=d.splitlines()[1]
    assert 'dm12ax7s.inc' in op and 'OPAx134.LIB' in aux and 'Xloop_U901_0' in aux
    return 'Renegade R1 through the two real divider loads and common receiver\n'+op+'\n'+pre+aux


def network(ground,mutual,pots=POTS):
    extra=[]
    for ref in sorted(pots):
        pins={key:('0' if n=='GND' else n) for key,n in POTS[ref]['pins'].items()}
        for key,n in pins.items():
            if n!='0' and ground:extra.append(f'CHG_{ref}_{key} {n} 0 {ground}p')
        if mutual:
            for a,b in ('12','13','23'):
                if pins[a]!=pins[b]:
                    extra.append(f'CHM_{ref}_{a}{b} {pins[a]} {pins[b]} {mutual}p')
    return '\n'.join(extra)+'\n'


def wired(seed,channel,volume,tone,gain,version='dual220',source='normal',early=237.11,pre=267.11,individual=None):
    d=toneblock(seed,version)
    clean=channel=='clean'
    assert clean or channel=='dirty'
    d+=f'Vearly B_EARLY 0 {early}\nVpre B_PRE 0 {pre}\nVsource PICKUP 0 DC 0 AC 1\n'
    d+='RK1A INPUT_STOP '+('CL_IN' if clean else 'DR_IN')+' .05\nRK1B '+('DR_G2' if clean else 'CL_G2')+' 0 .05\n'
    if not clean:
        for i in range(4):
            before=('.05','5p') if i%2==0 else ('1T','5p')
            for letter in 'RC':
                key=letter+'k2_'+str(i)
                old,=[s for s in d.splitlines() if s.startswith(key+' ')]
                assert old.split()[-1]==before[letter=='C']
                if letter=='R':d=d.replace(old,old.rsplit(' ',1)[0]+(' 1T' if i%2==0 else ' .05'))
    for ref,obj in POTS.items():
        fraction=volume if ref in ('RV3','RV8') else gain if ref=='RV4' else tone
        if individual:fraction=individual.get(ref,fraction)
        for end,f in (('A',1.-fraction),('B',fraction)):
            name=ref+end
            old,=[s for s in d.splitlines() if s.startswith(name+' ')]
            d=d.replace(old,old.rsplit(' ',1)[0]+f' {max(1,f*numeric(obj["value"]))}')
    if source=='unity':
        assert 'Rjack_normal jack_normal jack_tip .05' in d
        d=d.replace('Rjack_normal jack_normal jack_tip .05',
                'Eped pedal 0 external_send 0 1\nRped pedal jack_tip 100\nCret jack_tip 0 500p')
    else:assert source=='normal'
    return d+'Ccouple low acin 2.2u\nRsourceEq acin pad 43.2k\nRbottom pad 0 5.11k\n'


def run(d,ground=0.,mutual=0.,pots=POTS,steps=201,extra=False):
    s=network(ground,mutual,pots)
    txt=d+s+'.end\n'
    sp.load(txt)
    try:
        sp.cmd('op')
        dc={n:float(sp.vector('v('+n+')')[-1]) for n in ('external_send','low','cl_p1','dr_cf')}
        if extra:sp.cmd('ac dec 120 20 20000')
        else:sp.cmd(f'ac lin {steps} 0 20000')
        w={n:np.asarray(sp.vector('v('+n+')')).copy() for n in ('external_send','low','jack_tip')}
        f=np.real(sp.vector('frequency')).copy()
        assert all(np.isfinite(x).all() for x in w.values()) and abs(f[-1]-20000)<.01
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')
    return w,dc,sha256(txt.encode()).hexdigest(),f
