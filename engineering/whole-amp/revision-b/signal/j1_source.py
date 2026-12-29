"""Join J1, the loaded clean channel and the active filter input for single tones."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np

import cajun_travel as travel
from cajun_travel import check,fit,sf,direct,TRIAL
import drive_feed
from drive_feed import rewrite
import check_instrument_power_transfer as legacy
import check_instrument_source_loading as impedance

p=sf.p
sp=direct.ac.SP
E=fit.E
FREQ=np.array(sorted(set(legacy.FREQUENCIES).union(travel.FREQ)),float)
AMP=.1e-3  # Set the measured J1 voltage to 0.100 mV RMS after solving the source ratio.


def frontend(folder,line):
    raw=p.pl.net(folder,line)
    # The complete fixture places the added tone feed and original early filter after Vline.
    head=raw[raw.index('RSOURCE '):raw.index('R24 MIX_OUT ')]
    switch=raw[raw.index('RK1A INPUT_STOP '):raw.index('* superseded by native Main loop')]
    aux=raw[raw.index('Cloop_901 '):raw.index('Vpos pos15 ')]
    for item in ('R17 b_pre b_early 10k','C12 b_early 0 50u','Cblock CL_P1 tone_feed 680n','Rreturn tone_feed 0 10meg'):
        assert raw.splitlines().count(item)==1,item
        aux+=item+'\n'
    from combined import control
    ctrl=rewrite(control(head+switch+aux),gain=47,common=470,mid=10)
    assert 'RV3A CL_TREBLE_W CL_G2 1\n' in ctrl and 'RK1A INPUT_STOP CL_IN .05' in ctrl
    assert 'Rjack_normal jack_normal jack_tip .05' in ctrl
    assert 'Rsend_load external_send 0 10k' in ctrl
    return ctrl

def front_only(folder,line):
    base,_=p.source(folder,sf.bank.read(folder,line))
    txt=base.splitlines()
    extra=base[base.index('Vpos pos15 '):base.index('D601 SEND_IN ')]
    tail=base[base.rindex('.include ',0,base.index('Veqsense ')):base.index('* Divider replaced by the two-section')]
    rail=next(t for t in txt if t.startswith('Vdc1 b_pre '))
    opts=next(t for t in txt if t.startswith('.options '))
    assert 'TLV9152' in tail and 'OPAx134.LIB' in extra and 'Bsrcp srcp 0' in base
    return '\n'.join(['Pickup to the loaded buffer',txt[1],opts,rail,'Vsource PICKUP 0 DC 0 AC 1',
        frontend(folder,line),extra,tail,'.end',''])


def input_solve(d,ppd):
    names=('pickup','input','low','eqmid','external_send','b_early','cl_p1','b_pre','eq2_out')
    assert d.count('R1 INPUT INPUT_STOP 68000.0')==1
    d=d.replace('R1 INPUT INPUT_STOP 68000.0',
           'Vjack_test INPUT jack_inside 0\nR1 jack_inside INPUT_STOP 68000.0')
    sp.logs.clear()
    try:
        f,w,dc=direct.ac.run_ac(d,names,('vjack_test',),f'dec {ppd} 20 20000')
    except Exception:
        print(sp.logs[-12:],flush=True)
        raise
    finally:
        sp.cmd('remcirc')
    assert len(f)==3*ppd+1 and np.all(np.isfinite(f)) and np.all(np.diff(f)>0)
    assert all(np.isfinite(v).all() for v in w.values())
    assert np.max(abs(w['pickup']-1.))<1.e-6
    assert 7.45<dc['eqmid']<7.55 and 190<dc['b_early']<dc['b_pre']
    assert np.min(np.real(w['input']/w['vjack_test']))>0
    return f,w,dc

def db(f,z):
    assert np.min(abs(z))>0
    return 20.*np.interp(np.log(FREQ),np.log(f),np.log10(abs(z)))


def one(folder,line,ppd=480):
    d=front_only(folder,line)
    f,w,bias=input_solve(d,ppd)
    jack=w['input']/w['vjack_test']
    norm=w['low']/w['input']
    controls=[]
    if line=='220':
        # Mirror the four catalog examples in the earlier survey. Treat active outputs as resistive.
        models=[("Fender Pure Vintage '65 Strat",5900.,2.6,250000.),
                ("Fishman Fluence Single Width SSA/SSP",2000.,0.,None),
                ("EMG 81-TW",10000.,0.,None),
                ("Fishman Powerjack upper-resistance comparison",5000.,0.,None)]
        for name,r,l,pot in models:
            assert name in Path(impedance.__file__).read_text()
            for cable in (330,1000):
                cards=f'RSOURCE PICKUP INPUT {r:g}'
                if l:cards=f'RSOURCE PICKUP coil_end {r:g}\nLpickup coil_end INPUT {l:g}'
                if pot:cards+=f'\nRvolume_full INPUT 0 {pot:g}'
                inp=d.replace('RSOURCE PICKUP INPUT 20k',cards).replace(
                        'CCABLE INPUT 0 470p',f'CCABLE INPUT 0 {cable}p')
                j=2j*np.pi*f
                pred=1./(1.+(r+j*l)*(1./jack+j*cable*1.e-12+(1./pot if pot else 0.)))
                grid,raw,dc=input_solve(inp,ppd)
                assert np.array_equal(grid,f)
                err=float(max(abs(pred/raw['input']-1.)))
                scaled=float(max(abs(raw['low']/raw['input']/norm-1.)))
                print(name,cable,err,scaled,flush=True)
                assert max(err,scaled)<.001
                controls.append(dict(model=name,ohm=r,henry=l,pot_ohm=pot,pF=cable,
                    deck=p.fixture_hash(inp),jack_error=err,normalized_error=scaled,
                    jack_from_src_dB=db(f,raw['input']).tolist()))
    baseline=1./(1.+20.e3*(1./jack+2j*np.pi*f*470.e-12))
    delta=float(max(abs(baseline/w['input']-1.)))
    assert delta<1.e-4
    diff=max(abs(db(f,norm)-db(f[::2],norm[::2])))
    print('front',line,delta,diff,flush=True)
    return dict(line=line,deck=p.fixture_hash(d),dc=bias,controls=controls,points_per_decade=ppd,
        interpolation_shift_dB=float(diff),baseline_fraction_error=delta,source_to_jack_dB=db(f,w['input']).tolist(),
        jack_ohm=np.interp(np.log(FREQ),np.log(f),abs(jack)).tolist(),
        low_from_jack_dB=db(f,norm).tolist(),send_from_jack_dB=db(f,w['external_send']/w['input']).tolist())


def study(folder):
    lines=['220','108','132','198','120','242','235.4']
    rows=[one(folder,k) for k in lines]
    double=one(folder,'220',960)
    assert len(rows[0]['controls'])==8 and len(set(FREQ))==len(FREQ)
    paths=[Path(__file__)]+[Path(m.__file__) for m in (legacy,impedance,p,p.pl,drive_feed)]
    from combined import __file__ as control_path
    paths.append(Path(control_path))
    receipt=dict(release=False,hardware_verified=False,frequency_Hz=FREQ.tolist(),input_Vrms=AMP,rows=rows,
        finer=double,hashes={m.name:sha256(m.read_bytes()).hexdigest() for m in paths},
        scope='J1 jack voltage to LOW. Clean volume full. Midpoint tone. Standard 20 kilohm and 470 pF source. Active TLV9152 input filter present and terminated with 60 kilohms. The averaged bridge is a voltage-controlled source and draws no input current. Rails are fixed for AC. No pedal, no cold test and no output credit here.')
    (E/'j1-source.json').write_text(json.dumps(receipt,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':study(Path(sys.argv[1]))
