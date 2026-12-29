"""Confirm that the new normal-bias result survives a change in the initial voltage guesses."""
from pathlib import Path
from unittest.mock import patch
import sys,json
import numpy as np
import pilot_e as e
from pilot_e import pd,d,sha,read,HINTS
ROOT=Path(__file__).resolve().parent
DEST=ROOT/'evidence/normal-bias.json'
sp=d.rm.trial.sp
NODES=('eqref','bias5','eqmid','eq2_out','low','fx_return','dr_cf','dr_k3','pi_p1','pi_p2','el34_sa','el34_sb')
RATES=(20,1000,20000)
ALT=HINTS.replace('clamp)=7.5','clamp)=8.434').replace('xlow.n4200302)=0','xlow.n4200302)=0.00012').replace('dr_cf)=150','dr_cf)=149').replace('dr_k3)=0.964','dr_k3)=0.97')


def solve(net):
    assert '\n.ic ' not in net.lower() and ' uic' not in net.lower()
    assert 'VINPUT pedal 0 DC 0 AC 1' in net
    sp.logs.clear()
    sp.load(net)
    try:
        sp.cmd('optran 1 0 0 0 0 0')
        sp.cmd('op')
        assert any('No. of Data Rows : 1' in z for z in sp.logs),sp.logs[-2:]
        dc={node:float(sp.vector('v('+node+')')[-1])for node in NODES}
        assert max(abs(dc[k]-7.5)for k in NODES[:4])<.005
        gain=[]
        for hz in RATES:
            sp.cmd(f'ac lin 1 {hz} {hz}')
            input_v=complex(sp.vector('v(pedal)')[-1])
            assert abs(input_v-1)<1.e-9
            ratio=complex(sp.vector('v(fx_return)')[-1])/input_v
            gain.append([ratio.real,ratio.imag])
        assert sum('No. of Data Rows : 1' in z for z in sp.logs)==4
        issues=[z for z in sp.logs if any(k in z.lower()for k in ('failed','warning','error','aborted','stepping'))]
        assert not issues,issues[:3]
        return dict(dc_V=dc,complex_gain=gain,modeled_R17_A=(dc['eqref']-dc['bias5'])/e.R17,hash=d.rm.fixture_hash(net))
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def record(work,tag,model,number):
    cold={}
    original=d.rm.trial.low_level_gain
    def capture(net):
        if 'Rmidlimit' in net:cold[d.rm.fixture_hash(net)]=net
        return original(net)
    with e.use_e(),pd.selection(work,tag)as(cache,(stamp,doc,table)),patch.object(d.rm.trial,'low_level_gain',capture):
        (q,cal,deck),pcb=pd.common.design(cache,doc,table['table'],model,number)
    assert d.rm.fixture_hash(deck)==cal['transient']
    hot=d.rm.trial.change(deck,d.rm.trial.signal_source('pedal',q['hz'],1.35),'VINPUT pedal 0 DC 0 AC 1')
    assert d.rm.fixture_hash(hot)==cal['final']
    result={}
    for label,net in [('initial',cold[cal['initial']]),('final',hot)]:
        assert net.count(HINTS)==1 and net.count('Rmidlimit eqref bias5 10000')==1
        a=solve(net)
        b=solve(net.replace(HINTS,ALT))
        max_v=max(abs(a['dc_V'][k]-b['dc_V'][k])for k in NODES)
        delta=np.linalg.norm(np.subtract(a['complex_gain'],b['complex_gain']),axis=1)
        fraction=float(max(delta/np.linalg.norm(a['complex_gain'],axis=1)))
        assert max_v<1.e-4 and fraction<5.e-6,(max_v,fraction)
        if label=='initial':
            gain=float(np.linalg.norm(a['complex_gain'][1]))
            assert abs(gain*.1/np.sqrt(2)-cal['initial_Vrms'])<1.e-6
        result[label]=dict(standard=a,alternate=b,worst_dc_V=max_v,worst_gain_fraction=fraction)
        print('normal_bias.py',tag,model,label,max_v,fraction,a['modeled_R17_A'],flush=True)
    return dict(setting=tag,model=model,member=number,inputs=stamp,trim_ohm=cal['trim_ohm'],fixture=cal['transient'],results=result)


if __name__=='__main__':
    assert __debug__
    cases=[('half-all','heavier',1),('half-all','lighter',2),('catalog-drawn','masked',1),('catalog-drawn','bare',2)]
    data=dict(board='T05-E',code=sha(Path(__file__)),rates_Hz=RATES,nominal_ohm=e.R17,initial_guess=HINTS,alternate_guess=ALT,
        checks=[record(Path(sys.argv[1]),*case)for case in cases],hardware_verified=False,release=False,operation_authorized=False,
        transition_covered=False,method='Independent direct DC solves. No source or conductance stepping. No transient fallback.')
    text=json.dumps(data,separators=(',',':'),allow_nan=False)+'\n'
    if '--check' not in sys.argv:DEST.write_text(text)
    assert DEST.read_text()==text
