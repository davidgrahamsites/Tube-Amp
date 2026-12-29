"""Calculate the drive pot voltages, segment currents and energy for one short at a time."""
from pathlib import Path
from hashlib import sha256
from itertools import product
import json
import sys
import numpy as np
import drive_feed as df

f=df.f
src=f.panel.src
PANEL=['dr_gain_top','dr_gain_w','dr_treble_top','dr_treble_w','dr_bass_top','dr_bass_bottom','dirty_out']
PROBES=['dr_p1','dr_g2','dr_k2','dr_p2','dr_p3','dr_cf','dr_tone','dr_g3','dr_k3','sample_out']
ORIGINAL=['C8','C15','C16','C17']
SPLIT=['C8a','C8b','Cdba','Cdbb','C15','C16','C17']
LEVELS=[(0.,0.,0.,0.,0.),(1.,1.,1.,1.,1.),(.5,)*5,(0.,1.,0.,1.,0.),(1.,0.,0.,1.,1.),(1.,1.,0.,0.,1.),(0.,1.,1.,1.,1.),(1.,0.,1.,0.,1.)]


def trim(seed,knobs,active=True,new=True,gain=47,common=470,mid=10,leg='both',leak=1.e11,
         early=f.panel.LIVE,pre=f.panel.RAIL,cold=False):
    setting={'RV'+str(4+i):x for i,x in enumerate(knobs)}
    assert len(setting)==5
    text=f.wired(seed,'dirty',.5,.5,.5,individual=setting,version='native')
    d=('Drive channel and two divider loads\n'+text.splitlines()[1]+'\n'+text[text.index('XV2_1'):text.index('R1 INPUT')])
    # Use the actual first divider and its two shunts. The coupling capacitor feeds a high impedance.
    d+=f"""Vearly B_EARLY 0 {early}
Vpre B_PRE 0 {pre}
Rinput DR_IN 0 88000
Rupper dirty_out term_a 9.9meg
Rlower term_a 0 110500
Cload term_a sample_out 100n
Rload sample_out 0 1.18meg
.options reltol=1e-5 abstol=1e-12 vntol=1u method=gear
"""
    if new:d=df.rewrite(d,gain,common,mid,leg,leak)
    if not active:d+='Rk1 DR_G2 0 .05\n'
    if cold:
        d='\n'.join(s for s in d.splitlines() if not s.startswith(('XV','.include')))+'\n'
    assert d.count('RV')==10 and d.count('R22 ')==1
    return d


def simulate(seed,knobs,fault=None,cold=False,active=True,new=True,step=.0002,end=.501,
             rise=1e-6,short=10.,**kw):
    d=trim(seed,knobs,active,new,**kw,cold=cold)
    if fault:
        a,b,=[s.split()[1:3] for s in d.splitlines() if s.startswith(fault+' ')][0]
        if cold:d+=f'Rbad {a} {b} .001\n'
        else:d+=f'Vattack fire 0 PWL(0 0 .001 0 {.001+rise} 1)\nBbad {a} {b} I=v({a},{b})*(1e-14+v(fire)/{short})\n'
    d+='.end\n'
    nodes=PANEL+PROBES+(['midg','midt','dr_feed'] if new else [])
    dc,t,val=src.solve(d,nodes,step,end,cold=cold)
    q=t>=(0 if cold else .001)
    time=t[q]-(0 if cold else .001)
    z={k:a[q] for k,a in val.items()}
    z['0']=0.
    tracks={}
    for s in d.splitlines():
        if not s.startswith('RV'):continue
        tag,a,b,r=s.lower().split()
        if a==b:continue
        i=(z[a]-z[b])/float(r)
        watts=i**2*float(r)
        tracks[tag]=dict(peak_A=float(max(abs(i))),peak_W=float(max(watts)),
            energy_J=float(np.trapezoid(watts,time)),last_W=float(watts[-1]),
            max_drop_V=float(max(abs(z[a]-z[b]))))
    node=max(PANEL,key=lambda n:max(abs(z[n])))
    i=np.argmax(abs(z[node]))
    result=dict(deck=sha256(d.encode()).hexdigest(),knobs=knobs,active=active,split=new,cold=cold,
         fault=fault,rise_s=None if cold else rise,short_ohm=.001 if cold else short,
         dt=step,end_s=end,parts=kw,peak_V=float(abs(z[node][i])),signed_V=float(z[node][i]),
         where=node,when_s=float(time[i]),end_V=float(max(abs(z[n][-1]) for n in PANEL)),tracks=tracks,
         initial_dc={n:float(dc[n]) for n in nodes},
         grid_peak_V=float(max(z['dr_g2']-z['dr_k2'])),postbuffer_V=float(max(abs(z['sample_out']))),
         follower_V=[float(min(z['dr_cf'])),float(max(z['dr_cf']))])
    return result


def report(q):
    print(q['knobs'],q['active'],q['fault'],round(q['peak_V'],3),q['where'],
          round(q['when_s'],6),round(q['end_V'],3),round(q['grid_peak_V'],2),
          round(q['postbuffer_V'],3),flush=True)


if __name__=='__main__':
    seed=f.base(Path(sys.argv[1]))
    for new in (False,True):
        for k in LEVELS[:2]:
            for fault in [None,*(SPLIT if new else ORIGINAL)]:
                report(simulate(seed,k,fault,new=new))
