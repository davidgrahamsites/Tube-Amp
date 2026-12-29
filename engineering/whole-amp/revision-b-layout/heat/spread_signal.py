"""Small-signal loading of the V3 follower by the R22 spreader candidates."""
from pathlib import Path
import sys
import numpy as np
from profiles import make
from waveforms import E,SP,read,sha,dump

BASE='R18 R19 XV3_1 R21 R20 C14 XV3_6 R22 R23 C15 C16 C17 RV5A RV5B RV6A RV6B RV7A RV8A RV8B RDTref Cdba Cdbb RCdba RCdbb CTmid RTc RTd RTa RTb'.split()


def section(deck,b_pre,load):
    parts={k.split()[0]:k for k in deck.splitlines() if k.strip() and k.split()[0] in BASE}
    assert set(parts)==set(BASE)
    inc,=[k for k in deck.splitlines() if k.endswith('/dm12ax7s.inc"')]
    assert 'Rloop_913 dirty_out loop_n37 3.3meg' in deck
    text=['B1 V3 local sensitivity',inc,'.options reltol=1e-6 gmin=1e-10 rshunt=1e12 cshunt=1e-14',
          f'Vpre B_PRE 0 {b_pre:.13g}',*parts.values()]
    if load:text.append('Rload dirty_out 0 3.3meg')
    return text,Path(inc.split('"')[1])


def solve(section,cap=0.,probe=False):
    lines=section+['Vsignal DR_C3 0 DC 0 AC '+str(int(not probe)),
             'Itest 0 DR_CF DC 0 AC '+str(int(probe))]
    if cap:lines.append(f'Cplane DR_CF 0 {cap:.13g}p')
    SP.load('\n'.join(lines+['.end','']))
    try:
        SP.cmd('op')
        dc=SP.vector('v(dr_cf)')[0]
        SP.cmd('ac dec 40 20 20k')
        freq,cf,out=[np.array(SP.vector(x)) for x in ('frequency','v(dr_cf)','v(dirty_out)')]
        assert len(freq)==121 and np.allclose(freq.real[[0,-1]],[20.,20000.]),SP.logs[-10:]
        assert np.all(np.isfinite(out)) and np.min(abs(cf))>0
        return float(dc),freq.real,cf,out
    finally:
        SP.cmd('destroy all')
        SP.cmd('remcirc')


def transfer(lines,case,mean):
    dc,f,cf,ref=solve(lines)
    _,_,z,_=solve(lines,probe=True)
    assert abs(dc-mean)<.3,(dc,mean)
    rows={}
    for k,c in case.items():
        a,b,_,v=solve(lines,c)
        assert abs(dc-a)<1.e-5 and np.array_equal(b,f)
        ratio=v/ref
        gain=20*np.log10(abs(ratio))
        phi=np.angle(ratio,deg=True)
        err=float(max(abs(ratio-1/(1+2j*np.pi*f*z*c*1e-12))))
        assert err<1.e-7,err
        rows[k]=dict(cap_pF=c,gain20k_dB=float(gain[-1]),phase20k_deg=float(phi[-1]),
           max_abs_phase_deg=float(max(abs(phi))),max_abs_dB=float(max(abs(gain))),complex_error=err)
    return dict(dc_V=dc,baseline_V=mean,z20k_abs_ohm=float(abs(z[-1])),max_abs_ohm=float(max(abs(z))),
                f_Hz=f.tolist(),abs_ohm=abs(z).tolist(),cases=rows)


def run(folder):
    deck,q=make(folder,220,64,'drive')
    raw=E/'loss-waves-220-128.json'
    base=read(raw)['windows'][-1]
    volts=base['nodes']['b_pre']['mean']
    mean=base['cards']['R22']['mean_V']
    g=E/'r22-capacitance.json'
    extra={k:max(v['extra_pF'] for v in d['tests']) for k,d in read(g)['revisions'].items()}
    extra['five_times']=5*max(extra.values())
    data={}
    for load in (False,True):
        lines,triode=section(deck,volts,load)
        r=transfer(lines,extra,mean)
        print('spread_signal.py',load,r['dc_V'],r['z20k_abs_ohm'],r['cases']['mixed'],flush=True)
        data['shunt' if load else 'open']=r
    dep=[Path(__file__),Path(__file__).with_name('profiles.py'),triode,raw,g]
    dump(E/'r22-response.json',dict(inputs={p.name:sha(p) for p in dep},fixture=q['fixture'],B_PRE_V=volts,
        scope='Local V3 model. Use the warm 220 V rail mean. Drive DR_C3 from an ideal source. Test R913 open and returned to AC ground. Use projected incremental capacitance to ground. The extra five times trial is a sensitivity only. Exclude chassis fields and electrical isolation.',
        tests=data,hardware_verified=False,release=False))


if __name__=='__main__':run(Path(sys.argv[1]))
