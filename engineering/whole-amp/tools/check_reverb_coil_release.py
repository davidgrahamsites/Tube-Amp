"""Check the installed K3 driver path, inferred coil release and the added trip gate."""
from itertools import product
import json
from math import log
from pathlib import Path
from tempfile import TemporaryDirectory

from check_reverb_trip_shunt import CONTROL, SIM, export, relay_nets

CONTROL_SPEC = SIM.parent/'control-switching/contract.json'


def fall_time(L, R, initial, target, clamp):
    return L/R*log((initial+clamp/R)/(target+clamp/R))


def refine(row):
    # Midpoint integration of L di/dt = -Ri - Vf until the field-current crossing.
    current=row['initial_A']; t=0.; step=2e-6
    rate=lambda i: -(row['coil_ohm']*i+row['clamp_V'])/row['L_H']
    while current>row['dropout_trial_A']:
        current+=step*rate(current+.5*step*rate(current))
        t+=step
        assert t<.2
    return t


def gate_release(pull):
    # Allow 20 uA sourcing into an unpowered driver, two times the LVC Ioff limit.
    r=pull*1.02; c=4e-9; floor=.000020*r
    if floor>=.30:
        return dict(final_gate_V=floor,below_300mV_s=None)
    return dict(final_gate_V=floor,below_300mV_s=r*c*log((5.25-floor)/(.30-floor)))


def main():
    contract=json.loads(CONTROL_SPEC.read_text())
    coil=contract['coil']; family=coil['mpn']
    with TemporaryDirectory() as temp:
        xml=Path(temp)/'control.xml';export(CONTROL,xml)
        nets=relay_nets(xml,{'Q2','U2','R341','R342','D342'})
    assert nets['U2',9]==nets['R341',1]=='REV_Q'
    assert nets['R341',2]==nets['R342',1]==nets['Q2',1]=='REV_GATE'
    assert nets['Q2',3]==nets['D342',2]=='COIL_REV'
    gates={str(r):gate_release(r) for r in (100000,4700)}
    assert gates['100000']['below_300mV_s'] is None and gates['4700']['below_300mV_s']<100e-6
    # Active logic command budget is 100 us. Allow a further 3 ms contact travel
    # and 2 ms bounce sensitivity on top of coil electrical release.
    electronic=max(.0001,gates['4700']['below_300mV_s'])
    rows=[]
    for volts,temperature,tol,Lref,spread,clamp,drop in product(
        coil['voltage_V'],contract['relay_temperature_C'],(-coil['resistance_tolerance'],coil['resistance_tolerance']),
        coil['inductance_reference_H'],(1.,1.3),(0.,.35,.9),(1.,.5)):
        R23=coil['resistance_23C_ohm']*(1+tol)
        R=R23*(1+coil['copper_tcr_screen_per_C']*(temperature-23))
        L=Lref*spread;current=volts/R
        # The 5%-of-rated release voltage at 23 C is only a current proxy at
        # other temperatures. The half-threshold case checks slower dropout.
        target=drop*.05*12/R23
        electrical=fall_time(L,R,current,target,clamp)
        rows.append(dict(temperature_C=temperature,rail_V=volts,R23_ohm=R23,coil_ohm=R,
                         Lref_H=Lref,L_factor=spread,L_H=L,clamp_V=clamp,threshold_factor=drop,
                         initial_A=current,dropout_trial_A=target,electrical_s=electrical,
                         contact_settled_trial_s=electronic+electrical+.003+.002))
    worst=max(rows,key=lambda r:r['electrical_s'])
    fine=refine(worst)
    assert abs(fine-worst['electrical_s'])<2.1e-6
    ref=max((r for r in rows if r['L_factor']==1. and r['threshold_factor']==1.),key=lambda r:r['electrical_s'])
    previous=json.loads((SIM/'return-contact-drive.json').read_text())['dc']
    extra_I=5.25/(4700*.98)+.0001
    updated_hold=176e-6*(4.6-3.3)/(.030+previous['held_logic_additional_A']+extra_I)
    assert updated_hold>.005
    # The data sheet guarantees VOH >= VCC-0.1 V at 100 uA, not at the actual load.
    # Use its 3.0 V / 2.4 V output limit at -16 mA for a conservative stress check.
    gate_high_3V=2.4*4700*.98/(4700*.98+100*1.02)
    # Use a published 2.5 V Rds(on) condition only when the installed gate exceeds it.
    gate_high_45V=3.8*4700*.98/(4700*.98+100*1.02)
    record=dict(checkpoint='CB-327',hardware_verified=False,coil=family,
        native_gate='U2.9 REV_Q to R341 1k to Q2 gate, R342 100k to ground. D341 and D342 are parallel flyback paths.',
        proposed_gate='SN74LVC1G08 uses user REV_Q and latched return permission on the same control supply. Use 100 ohms in series and 4.7 kilohms to ground at Q2. Revoke play before logic falls out of its 4.75–5.25 V operating range.',
        unpowered_gate_by_pull_ohm=gates,VOH_trial_gate_at_3V=gate_high_3V,VOH_trial_gate_at_4p5V=gate_high_45V,
        added_logic_bound_A=extra_I,computed_logic_hold_s=updated_hold,
        timing=rows,worst=worst,reference_L_and_threshold_worst=ref,
        worst_electrical_midpoint_s=fine,within_25ms=sum(r['contact_settled_trial_s']<=.025 for r in rows),
        sources=['https://omronfs.omron.com/en_US/ecb/products/pdf/en-g5v2.pdf',
            'https://www.ti.com/lit/ds/symlink/sn74lvc1g08.pdf',
            'https://www.aosmd.com/sites/default/files/res/datasheets/AO3400A.pdf'],
        limits='Inductance and field-release proxies, fixed diode drops and mechanical allowance are sensitivities. A welded wet pole or a shorted Q2 defeats this route while +12 V survives. Reverb relay remains on its existing +12 V supply.')
    (SIM/'reverb-coil-release.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
