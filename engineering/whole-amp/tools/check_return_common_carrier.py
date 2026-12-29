"""Resolve idle BD carrier conversion from common to differential mode at the two filter legs."""
from hashlib import sha256
from itertools import product
import json
from math import pi
from pathlib import Path
import sys

import numpy as np

from check_return_bridge_pulse import SIM, hammond_bridge, injected_bridge
from check_return_bridge_waveform import FILTER_C, FILTER_L, LEG_R, change, sp


def sweep(deck, frequencies):
    sp.load(deck)
    sp.cmd("op")
    data={}
    for hz in frequencies:
        sp.cmd(f"ac lin 1 {hz} {hz}")
        d={n:complex(sp.vector(n)[0]) for n in ("v(fp)","v(fn)","v(fx_return)","i(lfilterp)","i(lfiltern)")}
        assert all(np.isfinite(v) for v in d.values())
        data[hz]=d
    sp.cmd("destroy all")
    sp.cmd("remcirc")
    return data


def main(sic,diode):
    prior=SIM/"return-bridge-pulse.json"
    nominal=injected_bridge(hammond_bridge(str(sic),str(diode),"active",10e-6,1,.2104))
    assert sha256(nominal.encode()).hexdigest()==json.loads(prior.read_text())["healthy_control_deck_sha256"]
    rows=[]
    for p,n in product((8,12),repeat=2):
        deck=nominal
        for leg,uh in (("p",p),("n",n)):
            deck=change(deck,f"Lfilter{leg} leg{leg} f{leg} {FILTER_L}",f"Lfilter{leg} leg{leg} f{leg} {uh}u")
        common=change(change(deck,"Vtestp srcp 0 DC 0 AC 0.5","Vtestp srcp 0 DC 0 AC 1"),
                      "Vtestn srcn 0 DC 0 AC -0.5","Vtestn srcn 0 DC 0 AC 1")
        freqs=[k*f for f in (376000,400000,424000) for k in (1,3,5,7,9)]
        common_results=sweep(common,sorted(set(freqs)))
        diff_results=sweep(deck,sorted(set(freqs)))
        for f in (376000,400000,424000):
            terms=[]
            for k in (1,3,5,7,9):
                hz=k*f
                cm,dm=common_results[hz],diff_results[hz]
                s=2j*pi*hz
                zp,zn=LEG_R+s*p*1e-6,LEG_R+s*n*1e-6
                # Nodal equations for two grounded equal capacitors and a differential
                # terminating load. The common/differential transfer ratio cancels that load.
                ratio=s*FILTER_C*(zn-zp)/(1+s*FILTER_C*(zp+zn)/2)
                h_cm=cm["v(fx_return)"]
                assert abs(h_cm-ratio*dm["v(fx_return)"]) < 1e-7
                assert abs(cm["v(fp)"]-cm["v(fn)"]-ratio*(dm["v(fp)"]-dm["v(fn)"])) < 1e-7
                # 0..15 V, 50% duty, identical 4 ns rise and fall (pulse edges centered).
                source_pk=30/(k*pi)*np.sinc(hz*4e-9)
                terms.append(dict(order=k,Hz=hz,common_input_Vpk=float(source_pk),
                                  receiver_phasor_Vpk=[float(v) for v in (h_cm.real*source_pk,h_cm.imag*source_pk)],
                                  winding_input_Vpk=abs(cm["v(fp)"]-cm["v(fn)"])*source_pk,
                                  leg_peak_A=[abs(cm[n])*source_pk for n in ("i(lfilterp)","i(lfiltern)")]))
            receiver_rms=np.sqrt(sum(abs(complex(*t["receiver_phasor_Vpk"]))**2 for t in terms)/2)
            rows.append(dict(positive_uH=p,negative_uH=n,carrier_Hz=f,receiver_fundamental_Vpk=abs(complex(*terms[0]["receiver_phasor_Vpk"])),
                             receiver_five_terms_Vrms=receiver_rms,wind_fundamental_Vpk=terms[0]["winding_input_Vpk"],
                             leg_five_terms_Arms=[np.sqrt(sum(t["leg_peak_A"][i]**2 for t in terms)/2) for i in (0,1)],
                             common_deck_sha256=sha256(common.encode()).hexdigest(),terms=terms))
    for f in (376000,400000,424000):
        a,b=(next(r for r in rows if (r["positive_uH"],r["negative_uH"],r["carrier_Hz"])==(p,n,f)) for p,n in ((8,12),(12,8)))
        for u,v in zip(a["terms"],b["terms"],strict=True):
            assert abs(complex(*u["receiver_phasor_Vpk"])+complex(*v["receiver_phasor_Vpk"]))<1e-7
    out=dict(checkpoint="CB-398",hardware_verified=False,source_sha256={prior.name:sha256(prior.read_bytes()).hexdigest()},
             scope="Linearized active return port and ideal transformer winding at RF, two shunts open. Identical phase and duty on both outputs. Native common-mode AC checked against a separate differential excitation. Five sinusoidal carrier harmonics, 4 ns centered edges. Winding interwinding capacitance, RF core/loss, choke self-resonance, actual PWM and demodulation unmeasured.",rows=rows)
    (SIM/"return-common-carrier.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
    for r in rows:
        print(r["positive_uH"],r["negative_uH"],r["carrier_Hz"],r["receiver_fundamental_Vpk"],r["leg_five_terms_Arms"])


if __name__=="__main__":
    main(*(Path(s) for s in sys.argv[1:]))
