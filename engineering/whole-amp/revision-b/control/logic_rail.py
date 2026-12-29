"""Compare protection against one regulator fault on the logic rail. No native adoption."""
from pathlib import Path
from hashlib import sha256
import sys
import json
import numpy as np
import u5_spice as nd
from feeds import cement

START=.00010005
LO,HI=cement(8.10,8.30)
OUTPUT=nd.ROOT/'evidence'
TRIP=5.57


def net(model,kind,local,*,bus=13.2,load=.01,feed=None,drop=.080,cap=.33,
        esr=.03,added_esr=.02,lead_nH=.5,voltage=5.,guard=True,links=2,separator=0.,
        rise=1.,discharge=False,command=None,case_ohm=2.7,filter_nH=0.,dc=.025,remote=0.,load2=None,slew_us=1.,bulk=47.,bulk_esr=.6,upstream=True):
    if feed is None:feed=LO
    mode={'diode':'D206_short','d209a':'D209_short','d209b':'second_short',
          'pass':'U5_pass_short','hard':'input_short'}.get(kind,'intact')
    d=nd.baseline(model,links,mode,bus,load)
    d=d.replace('R803 bus mid 10',f'R803 branch mid {feed/2}').replace('R804 mid inp 9.1',f'R804 mid inp {feed/2}')
    d=d.replace('C205 inp 0 330n',f'C205 in_cap 0 {cap}u\nRdec in_cap inp {max(separator,1e-4)}')
    d=d.replace('C207 c d 47u',f'C207 c d {bulk}u').replace('Resr b c 0.6',f'Resr b c {bulk_esr}')
    d=d.replace('R206 out local_c 0.03',f'R206 out local_c {esr}')
    d=d.replace('20*(5-V(out))',f'20*({voltage}-V(out))')
    if guard:
        d=d.replace('D206 out bus D4007','D206 out dm D4007\nD206B dm bus D4007')
        d=d.replace('Sfailed bus out trip 0 SHORT','Sfailed dm out trip 0 SHORT')
        if kind=='diode2':
            d+='Sfailed bus dm trip 0 SHORT\n'
    if not upstream:
        assert guard and kind not in ('diode','diode2')
        d=d.replace('D206 out dm D4007\nD206B dm bus D4007\n','')
        assert 'D206 ' not in d and 'D206B ' not in d
    if filter_nH:
        d=d.replace('Rfeed out a 0.07','Rfeed logic a 0.07')
        d=d.replace('R215 out','R215 logic').replace('Bload out','Bload logic').replace('V(out)/2.5','V(logic)/2.5')
        d+=f'Rwire out damp {dc}\nLfilter damp logic {filter_nH}n\n'
    else:
        d+='Ecopy logic 0 out 0 1\n'
    source='logic' if filter_nH else 'out'
    if load2 is not None:
        d+=f'Vstep change 0 PWL(0 {load} {START} {load} {START+slew_us*1e-6} {load2})\n'
        source_current='V(change)'
    else:
        source_current=str(load)
    old=f'Bload {source} 0 I={load}*min(max(V({source})/2.5,0),1)'
    assert d.count(old)==1
    new=f'Bload {source} 0 I={source_current}*{1.-remote}*min(max(V({source})/2.5,0),1)'
    if remote:
        new+=f'\nBfar b d I={source_current}*{remote}*min(max(V(b,d)/2.5,0),1)'
    d=d.replace(old,new)
    if local:
        d+=f'Lclose {source} link {lead_nH}n\nRclose link cm {added_esr}\nCclose cm 0 {local}u\n'
    off='1'
    cl='0'
    if command is not None:
        # Turn on an input shunt, then open the supply. Also test a missing shunt or a stuck breaker.
        when=START+command['clamp_us']*1e-6
        when2=START+command['breaker_us']*1e-6
        if command['shunt']:
            cl=f'PWL(0 0 {when} 0 {when+0.2e-6} 1)'
        if command['open']:
            off=f'PWL(0 1 {when2} 1 {when2+0.2e-6} 0)'
    d+=f"""Vpermit en 0 {off}
Sfe bus branch en 0 ef
.model ef SW(Ron={drop} Roff=1e11 Vt=.5 Vh=.05)
Cafter branch 0 1u
Vcl word 0 {cl}
Rsh inp drain {case_ohm}
Sguard drain 0 word 0 sh
.model sh SW(Ron=.1 Roff=1e11 Vt=.5 Vh=.05)
"""
    if discharge:
        d=d.replace(f'Vbus bus 0 PWL(0 0 5m {bus})',f'Vbus bus 0 PWL(0 {bus} 100u {bus} 101u 0)')
    # Start at DC. Copy the native fault endings. Make the fault contact rise time explicit.
    d+=f'.nodeset v(inp)={bus-(load+.011)*feed} v(out)={voltage} v(logic)={voltage} v(b)={voltage} v(d)=0\n'
    d=nd.finite(d,rise,START)
    return d


def simulate(model,kind,local,*,stop=.00055,step=.25,shunt=1e-12,**c):
    d=net(model,kind,local,**c)
    t,w,h=nd.solve(d,['out','logic','inp','branch','drain','b','d','@dinternal[id]'],stop=stop,step=step*1e-6,
                   compact=True,shunt=shunt)
    out=w['logic']
    before=np.interp(90e-6,t,out)
    assert before>=4.64 and before<=5.251,(kind,before)
    use=t>=START-1.e-6
    far=w['b']-w['d']
    hit=np.flatnonzero(out>=TRIP)
    # Use the first continuous full microsecond, including the time to qualify it.
    edge=np.diff(np.r_[False,out>=TRIP,False].astype(int))
    valid=[t[a]+1.e-6 for a,b in zip(np.flatnonzero(edge>0),np.flatnonzero(edge<0)) if t[b-1]-t[a]>=1.e-6]
    order=float((valid[0]-START)*1.e6) if valid else None
    spike=use & (t<=START+1e-6)
    def top(signal):
        return float(max(signal[use]))
    def area(signal):
        return float(np.trapezoid(signal[use],t[use]))
    cur=(w['inp']-w['drain'])/c.get('case_ohm',2.7)
    return dict(deck=h,condition=kind,local_uF=local,step_us=step,extra_pF=shunt*1.e12,inputs=c,samples=len(t),
           qualified_us=order,minimum_V=-top(-out),far_peak_V=top(far),far_min_V=-top(-far),far_end_V=float(far[-1]),
           far_start_V=float(np.interp(90e-6,t,far)),far_first_us_V=float(max(far[spike])),
           start_V=float(before),peak_V=top(out),u5_pin_peak_V=top(w['out']),terminal_V=float(out[-1]),peak_first_us_V=float(max(out[spike])),
           peak_at_us=float((t[out.argmax()]-START)*1e6),trip_us=float((t[hit[0]]-START)*1e6) if hit.size else None,
           high_us=area((out>=6.).astype(float))*1e6,reverse_V=top(w['out']-w['inp']),
           junction_A=top(w['@dinternal[id]']),shunt_peak_A=top(cur),shunt_J=area(cur**2*c.get('case_ohm',2.7)))


def front(folder):
    model=nd.card(folder)
    for kind in ('diode','pass'):
        for guard in (False,True):
            for local in (0,10,47):
                r=simulate(model,kind,local,guard=guard)
                print(kind,guard,local,r['peak_V'],r['peak_first_us_V'],r['trip_us'],flush=True)


if __name__=='__main__':
    front(Path(sys.argv[1]))
