"""Repeat the two same-sign corners and test combined tolerances under explicit assumptions."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import argparse
import json

from return_review import transfer,NOMINAL,NAMES
from return_transients import calibrated,tone,calibration_base,trial,OUT,fixture_hash,NOM


def ratio(x):
    return abs(transfer(20000,x)/transfer(1000,x))


def extremes(cap,resistor):
    # Include the 2.2 uF part at initial tolerance. No temperature model for the 1.5 uF coupling.
    allowance=[resistor]*4+[.05,cap,cap,.20]
    options=[]
    for signs in product((-1,1),repeat=len(allowance)):
        parts=[n*(1+d*s) for n,d,s in zip(NOMINAL,allowance,signs,strict=True)]
        options.append((ratio(parts)/ratio(NOMINAL),parts))
    return min(options),max(options)


def stress(standard,values):
    d=standard
    for i,old in enumerate(['Rtop acin pad 43.2k','Rbottom pad eqmid 5.11k','Rlp1 pad sumlp 5.49k',
                           'Rlp2 sumlp pluslp 10k','Ccouple low acin 2.2u',None,None,'Reqchip signal 0 60k']):
        if old is not None:
            d=trial.change(d,old,old.rsplit(' ',1)[0]+f' {values[i]:.12g}')
    return calibrated(d,round(values[5]*1e12,6),round(values[6]*1e12,6),560)


def cases(base):
    # Check numerical resolution without changing the CB-495 R616 value.
    for c in (.02,.05):
        for sign in (1,-1):
            factor=1+sign*c
            d,leg,y=calibrated(base,1500*factor,820*factor,100)
            yield dict(group='refinement',signed_pct=100*c*sign,R616_ohm=100),d,leg,y,2400
    # Use the proposed R616 for the mixed component trials. Keep the earlier mixer.
    for c,r in ((.020,.001),(.0218,.0025),(.0118,.0025)):
        for i,(scale,parts) in enumerate(extremes(c,r)):
            d,leg,y=stress(base,parts)
            yield dict(group='combined',filter_C_fraction=c,resistor_fraction=r,R616_ohm=560,
                       extreme=['low_output','high_output'][i],parts_SI=dict(zip(NAMES,parts)),
                       ideal_relative_to_nominal=scale),d,leg,y,1200
    # Virtual instrument load only. No instruction to attach equipment to the amp.
    d,leg,y=calibrated(base,1500,820,560)
    for pf in (12,100):
        loaded=trial.change(d,'.end',f'Rmeter fx_return 0 10meg\nCmeter fx_return 0 {pf}p\n.end')
        fixed_leg_y=trial.low_level_gain(loaded)*.1/trial.sqrt(2)
        yield dict(group='virtual_load',R616_ohm=560,pF=pf,parallel_Mohm=10,
                   unprobed_low_Vrms=y),loaded,leg,fixed_leg_y,1200


def main(sic,tlv,scratch):
    scratch.mkdir(exist_ok=True)
    base,source=calibration_base(sic,tlv)
    rows=[]
    for i,(description,d,leg,y,step) in enumerate(cases(base)):
        key=dict(**description,ground_leg_ohm=leg,small_signal_Vrms=y,max_steps_basis=step,
                 circuit_sha256=fixture_hash(d),runner_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
        print(i,description['group'],description.get('filter_C_fraction'),description.get('extreme'),flush=True)
        path=scratch/f'stress-{i:02}.json'
        if path.exists() and json.loads(path.read_text())['case']==key:
            result=json.loads(path.read_text())
        else:
            result=dict(case=key,tone=tone(d,20000,step))
            path.write_text(json.dumps(result,allow_nan=False))
        print('JR1',result['tone']['JR1']['fundamental_Vpk'],result['tone']['signed_margin_V'],flush=True)
        rows.append(result)
    report=dict(hardware_verified=False,source=source,frequency_Hz=20000,source_Vpk=1.35,
                method='Four smaller time steps for CB-495. For each tolerance set choose two adverse 20 kHz to 1 kHz ratios from the 256 ideal filter endpoints. Recalibrate before simulating those six points with R616 at 560 ohm. Virtual loads keep the unprobed trim.',
                limits='CB-441 style allowance over 60 K adds 25 ppm/K to resistor and 30 ppm/K to capacitor initial grades. This is a stress scenario, not measured drift. The nominal winding, bridge, old mixer and all other limitations still apply. Instrument loading is hypothetical.',
                rows=rows)
    (OUT/'limits.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ('sic','tlv','scratch'):
        parser.add_argument(key,type=Path)
    main(**vars(parser.parse_args()))
