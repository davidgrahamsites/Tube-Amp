"""Run the H nominal matrix and compare G, the previous trial and two routing controls."""
import probe as p
from probe import h,ti,np


def run(parts,area,old,lib):
    rows=[]
    audio=[]
    src=h.g.board()
    raw=h.g.shunts(src)
    for state in p.STATES:
        va,vp,heavy,source=state
        d=h.fixture(parts,area,state)
        f,z,bias=p.transfer(d,lib)
        # Compare both prior designs using the same solver and source resistance.
        gbase=h.g.fixture(src,raw,va,vp,source,heavy)
        gg,gv=ti.audio(h.g.trial(gbase,vp,'G',heavy),lib)
        tg,tv=ti.audio(h.g.trial(gbase,vp,'feedback',heavy),lib)
        assert np.array_equal(f,gg) and np.array_equal(f,tg)
        # Separate changes in the capacitor examples and the expanded copper coverage.
        _,matched,_=p.transfer(h.fixture(parts,area,state,match=True),lib)
        short={n:area[n] for n in h.g.NETS+('FB','COMP')}
        _,ten,_=p.transfer(h.fixture(parts,short,state,match=True),lib)
        audio.append(dict(**p.key(state),bias=bias,
            H_vs_G=p.compare(f,z,gv),H_vs_trial=p.compare(f,z,tv),
            matched_vs_trial=p.compare(f,matched,tv),ten_vs_trial=p.compare(f,ten,tv),
            added_six=p.compare(f,matched,ten),example_caps=p.compare(f,z,matched)))
        for unit in ('A','B'):
            loop=p.sweep(d,lib,unit)
            step=p.pulse(d,lib,unit)
            ref={r['variant']:r for r in old['rows'] if r['unit']==unit and
                 all(r[k]==v for k,v in p.key(state).items())}
            diff={}
            for key in ['G','feedback']:
                r=ref[key]
                diff[key]=dict(PM_deg=loop['minimum_phase_deg']-r['loop']['minimum_phase_deg'],
                               GM_dB=loop['minimum_gain_dB']-r['loop']['minimum_gain_dB'],
                               step_mV=step['peak_mV']-r['step']['peak_mV'])
            rows.append(dict(**p.key(state),unit=unit,loop=loop,step=step,change=diff))
            print(state,unit,loop['minimum_phase_deg'],loop['minimum_gain_dB'],step['peak_mV'],step['settle_us'],flush=True)
    return dict(files=h.sources('nominal.py'),area=area,model=dict(R17_ohm=10000,
        shunt_scale=[1,2],probe_pF=[0,15],temperature_C=25,edge_ns=20,max_step_ns=40,
        step_mV=10,duration_us=161,band_Hz=[10,1e8],points_per_decade=100,
        C6_pF=18,C9_pF=47,matched_pF=[20,48],criteria=h.analysis.THRESHOLDS),
        rows=rows,audio=audio)


if __name__=='__main__':
    print('feedback-recheck nominal.py',flush=True)
    p.script(run,'nominal.json')

