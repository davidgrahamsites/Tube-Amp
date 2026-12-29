"""Cross-check reciprocal port signs and current balance with the unmodified K circuit."""
from fixture_k import *
from transformer import ratios,TAPS
import json
NODES=('fx_return','nfb_node','speaker','pi_g1','ot_4','sec_high','tap_core','pa_core','pb_core','b_main','driver')
CHANNELS=('lpa','lpb','lslow','lshigh')
def solve(d,reference):
    sp.logs.clear()
    sp.load(d)
    try:
        branches=[('e' if reference is not None and k!=CHANNELS[reference] else '')+k for k in CHANNELS]
        sp.cmd('save '+' '.join(['v('+n+')'for n in NODES]+['i('+k+')'for k in branches]))
        def sample():
            vs={k:np.array(sp.vector('v('+k+')'))for k in NODES}
            ii=np.array([sp.vector(k+'#branch')for k in branches])
            assert all(np.isfinite(x).all() for x in list(vs.values())+[ii])
            return vs,ii
        sp.cmd('op')
        dc=sample()
        sp.cmd('ac dec 32 20 2e6')
        freq=np.real(sp.vector('frequency'))
        return dc,sample(),freq
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')

def compare(pair,f,ref):
    gains=ratios(ref)
    idx=[k for k in range(4) if k!=ref]
    (x,i),(y,j)=pair
    peak=lambda z:float(np.max(np.abs(z)))
    vdelta={k:peak(x[k]-y[k]) for k in NODES}
    idelta=peak(i[idx]-j[idx])
    mag=peak(gains@i-j[ref])
    voltages=np.array([y['pa_core']-y['b_main'],y['b_main']-y['pb_core'],y['tap_core'],y['sec_high']-y['ot_4']])
    v=voltages[ref]
    power=peak((voltages[idx]*np.conj(j[idx])-v*np.conj(j[idx]*gains[idx,None]))/(1 if np.all(np.asarray(f)==0) else 2))
    node,other,resistance=('sec_high','speaker',.05857864376269051) if ref==3 else ('tap_core','ot_4',.1414213562373095)
    residual=j[ref]+(y[node]-y[other])/resistance+(1.e-12+2j*np.pi*f*1.e-14)*y[node]-gains[idx]@j[idx]
    return dict(voltage_delta_V=vdelta,current_delta_A=idelta,magnetizing_delta_A=mag,
                power_imbalance_VA=power,secondary_balance_A=peak(residual),peak_speaker_V=peak(y['speaker']))

def test(label,ref):
    case,cg,_=CASES[label]
    bank=(1198.,float(cg))
    data=sw.board()
    trim,level=sw.calibrate(data,case,bank)
    s=sw.variant(sw.fixture(data,case,'held',trim,bank=bank),12500,'active')
    u=reciprocal(s,ref)
    a,b,f=solve(s,None)
    c,d,g=solve(u,ref)
    assert len(f)==161 and np.array_equal(f,g) and np.allclose(f,np.geomspace(20,2.e6,161))
    assert 'VINPUT pedal 0 DC 0 AC 1' in s
    res=dict(reference_index=ref,case=label,inputs=[fingerprint(s),fingerprint(u)],points=len(f),dc=compare((a,c),0,ref),ac=compare((b,d),f,ref))
    for tag in ('ac','dc'):
        item=res[tag]
        assert max(item['voltage_delta_V'].values())<2.e-5
        assert item['voltage_delta_V']['speaker']<1.e-6
        assert item['current_delta_A']<2.e-7 and item['magnetizing_delta_A']<2.e-7
        assert item['secondary_balance_A']<1.e-9 and item['power_imbalance_VA']<1.e-9
    print(label,ref,res['ac']['voltage_delta_V']['speaker'],flush=True)
    return res
if __name__=='__main__':
    assert __debug__
    result=[test(x,r) for r in (2,3) for x in ('783','781','780H','780L')]
    p=OUT/'ac.json'
    if sys.argv[1]=='--save':p.write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    assert read(p)==result
