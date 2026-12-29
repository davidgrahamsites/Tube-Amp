"""1 kHz loaded comparison of the Rigol source and two grounded scope inputs.

Use the saved trial winding. Keep the voltage across the winding, the
open-circuit generator voltage and the measured differential voltage separate.
"""
from cmath import phase
from hashlib import sha256
from itertools import product
import json
from math import degrees, pi, sqrt
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
INPUT=ROOT.parent/'simulation/mable-filter-trial.json'
E=ROOT/'evidence'
MODEL=json.loads(INPUT.read_text())['winding']
F=1000.
W=2j*pi*F
N=MODEL['ratio']
RIGOL=50.
RLO=MODEL['low_r_ohm']
RHI=MODEL['high_r_ohm']
SERIES=RLO+W*(MODEL['leakage_low_uH']*1e-6)
VLOW=.1


def probe(R,C):
    return 1./R+W*C


def solve(mag,load,cap,tip1=0j,tip2=0j,input_tip=0j):
    # When the winding floats, tip 1 and tip 2 are in series through the common.
    pair=tip1*tip2/(tip1+tip2) if tip1 and tip2 else 0j
    out=probe(load,cap)+pair
    copper=1.+RHI*out
    core=N*N*out/copper+1./(W*mag)
    primary=1.+SERIES*core
    winding=core/primary
    transfer=N/primary/copper
    source=1.+RIGOL*(winding+input_tip)
    # Independently work backward from 1 V RMS between P and B.
    iout=out
    ec=(1.+RHI*iout)/N
    ilo=N*iout+ec/(W*mag)
    vlo=ec+ilo*SERIES
    vs=vlo+(ilo+vlo*input_tip)*RIGOL
    assert abs(1/vlo-transfer)<1e-11 and abs(vs/vlo-source)<1e-11
    g=abs(transfer)
    return dict(gain=g,phase_deg=degrees(phase(transfer)),input_impedance_ohm=abs(1/winding),
        current_rms_mA=abs(VLOW*winding)*1000,
        if_high_Z_display_100mV_input_rms_mV=VLOW/abs(source)*1000,
        open_rms_mV_for_measured_input=VLOW*abs(source)*1000,
        output_rms_V_for_measured_input=VLOW*g,source_factor=abs(source))


def sequence(mag,load,cap,ohm,pf):
    tip=probe(ohm,pf*1e-12)
    before=solve(mag,load,cap,input_tip=tip)
    during=solve(mag,load,cap,tip1=tip,tip2=tip)
    # The source is held fixed between readings. The actual low voltage may shift.
    ratio=before['source_factor']/during['source_factor']
    apparent=during['gain']*ratio
    return dict(mag_H=mag,load_ohm=load,load_nF=cap*1e9,probe_ohm=ohm,tip_pF=pf,
        before=before,during=during,input_during_mV=1000*VLOW*ratio,
        apparent_gain=apparent,output_during_V=VLOW*apparent,
        relative_to_unprobed_pct=100*(apparent/before['gain']-1.))


def main():
    assert MODEL['model']=='MATR0206_half' and abs(N-sqrt(8000/8)/2)<1e-12
    assert MODEL['assumed_low_H']==.1 and RLO==.5 and RHI==172.5
    nominal=solve(.1,50e3,2.7e-9)
    assert abs(nominal['output_rms_V_for_measured_input']-1.572)<.0001
    direct=sequence(.1,50e3,2.7e-9,10e6,20)
    # Endpoints are sensitivity examples. Neither instrument specification nor a purchase claim.
    matrix=[sequence(h,r,c*1e-9,zc,pf) for h,r,c,(zc,pf) in product(
        (.1,.15),(49500.,50500.),(2.565,2.835),
        ((10e6,10),(10e6,20),(10e6,30),(1e6,100)))]
    def bounds(rows):
        return {k:[min(x[k] for x in rows),max(x[k] for x in rows)] for k in
                ('input_during_mV','apparent_gain','output_during_V','relative_to_unprobed_pct')}
    receipt=dict(hardware_verified=False,release=False,frequency_Hz=F,model=MODEL,
        source_ohm=RIGOL,measured_input_rms_V=VLOW,plain=nominal,pair=direct,
        higher_impedance=bounds([x for x in matrix if x['probe_ohm']==10e6]),
        lower_impedance=bounds([x for x in matrix if x['probe_ohm']==1e6]),
        scope='One low-side probe during the two input readings. Two matched tips on P and B during the middle reading. Probe commons stay on terminal 0. No interwinding capacitance, other earth path, scope gain error, saturation or physical measurement. No isolation credit.',
        cases=matrix,hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in (INPUT,Path(__file__))})
    (E/'loose-fixture.json').write_text(json.dumps(receipt,indent=1,allow_nan=False)+'\n')
    print(json.dumps({k:receipt[k] for k in ('plain','pair','higher_impedance','lower_impedance')}))


if __name__=='__main__':
    main()
