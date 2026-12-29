"""Check the reverse-driven Hammond winding against its published 1 kHz impedance."""
from argparse import ArgumentParser
import json
from math import pi,sqrt
from pathlib import Path

from check_1608a_return_drive import hammond_bridge
from check_return_bridge_waveform import change, SIM, FILTER_C, FILTER_L, LEG_R, sp
from check_return_output_feedback import injected_bridge
from check_return_playing_matrix import digest, store

FREQUENCY_HZ = 1000.
LEAKAGE_H = 10e-6
JW = complex(0,2*pi*FREQUENCY_HZ)


def open_winding(coil_r,inductance,g):
    # The supplier measured across the external leads. Include the copper and
    # trial leakage in series with the excitation branch when fitting magnitude.
    return coil_r+JW*LEAKAGE_H+1/(g+1/(JW*inductance))


def fit_conductance(coil_r,inductance,impedance):
    lo,hi=0.,.1
    assert abs(open_winding(coil_r,inductance,lo))>impedance>abs(open_winding(coil_r,inductance,hi))
    for _ in range(65):
        mid=(lo+hi)/2
        if abs(open_winding(coil_r,inductance,mid))>impedance:
            lo=mid
        else:
            hi=mid
    return (lo+hi)/2


def loaded(target,port,transformer,g):
    transfer=complex(*port['transfer'])
    admittance=complex(*port['admittance_S'])
    vp=target/transfer
    high_current=vp*admittance
    r_high=transformer['high_winding_DCR_ohm']
    r_low=transformer['driven_winding_DCR_ohm']
    ratio=transformer['turns_ratio']
    inductance=transformer['specified_OC_H_at_1kHz_1V']['16_ohm_winding']
    emf=(vp+r_high*high_current)/ratio
    low_current=ratio*high_current+emf*(g+1/(JW*inductance))
    filtered=emf+(r_low+JW*LEAKAGE_H)*low_current
    supply_current=low_current+JW*FILTER_C/2*filtered
    drive=filtered+2*(LEG_R+JW*FILTER_L)*supply_current
    watts=(drive*supply_current.conjugate()).real/2
    loss=abs(emf)**2*g/2
    components=(abs(vp)**2*admittance.real+r_high*abs(high_current)**2+
                r_low*abs(low_current)**2+2*LEG_R*abs(supply_current)**2)/2+loss
    assert abs(watts-components)<1e-10
    return dict(high_target_Vpk=target,bridge_Vpk=abs(drive),bridge_Apk=abs(supply_current),
                low_winding_Apk=abs(low_current),excitation_Vrms=abs(emf)/sqrt(2),
                shunt_loss_W=loss,real_drive_W=watts,power_balance_error_W=abs(watts-components))


def integrated(sic,diode,state,target,inductance,g):
    deck=injected_bridge(hammond_bridge(str(sic),str(diode),state,LEAKAGE_H,1,inductance))
    if g:
        line=f'Lmag ex fn {inductance}'
        deck=change(deck,line,line+f'\nRloss425 ex fn {1/g:.15g}')
    sp.load(deck)
    try:
        sp.cmd('op')
        sp.cmd('ac lin 1 1000 1000')
        receiver=complex(sp.vector('v(fx_return)')[0])
        current=(complex(sp.vector('i(vtestn)')[0])-complex(sp.vector('i(vtestp)')[0]))/2
        amplitude=target/abs(receiver)
        return dict(bridge_Vpk=amplitude,real_drive_W=amplitude**2*current.real/2)
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def main(sic,diode,sheet):
    if digest(sheet)!='991dd7a85aa048e19c5ed0c2f4d69f5c2f859e4cb70a3d45e0ece2623367b53d':
        raise ValueError('Review the revised manufacturer sheet before reusing these values')
    winding=SIM/'1608a-return-drive.json'
    source=SIM/'transformer-return-window.json'
    transformer=json.loads(winding.read_text())
    interface=json.loads(source.read_text())
    r=transformer['driven_winding_DCR_ohm']
    inductance=transformer['specified_OC_H_at_1kHz_1V']['16_ohm_winding']
    z=transformer['low_winding_impedance_magnitude_ohm_at_1kHz_1V']
    assert (r,inductance,z)==(.379,.2104,642.8)
    baseline_z=abs(open_winding(r,inductance,0))
    g=fit_conductance(r,inductance,z)
    fitted=open_winding(r,inductance,g)
    assert abs(abs(fitted)-z)<1e-9
    states=[]
    for state in ('active','muted'):
        conditions=next(v for v in interface['strong_sines'] if v['state']==state and v['Hz']==FREQUENCY_HZ)
        port=next(v for v in interface['loads'] if v['state']==state and v['Hz']==FREQUENCY_HZ)
        for label,conductance in (('nominal_inductor',0),('magnitude_fit',g)):
            calc=loaded(max(conditions['receiver_Vpk']),port,transformer,conductance)
            sim=integrated(sic,diode,state,calc['high_target_Vpk'],inductance,conductance)
            err=max(abs(sim[k]/calc[k]-1) for k in sim)
            assert err<.001,(state,label,err)
            states.append(dict(state=state,model=label,**calc,simulated=sim,
                               solver_relative_error=err))
    nominal=next(v for v in states if v['state']=='active' and v['model']=='nominal_inductor')
    original=next(v for v in transformer['rows'] if (v['state'],v['magnetizing_basis'],
                  v['leakage_low_uH'],v['copper_scale'])==('active','from_driven_winding',10,1))
    old=next(x for x in original['tones'] if x['Hz']==FREQUENCY_HZ)
    assert abs(nominal['real_drive_W']-old['modeled_power_W'])<1e-8
    assert abs(nominal['bridge_Vpk']-old['drive_Vpk'])<1e-6
    paths=[Path(__file__),Path(__file__).with_name('check_1608a_return_drive.py'),Path(__file__).with_name('check_return_output_feedback.py'),winding,source,sic,diode,sheet]
    store(SIM/'return-winding-loss.json',dict(checkpoint='CB-425',hardware_verified=False,
          manufacturer='https://www.hammfg.com/files/parts/pdf/1608A.pdf',source_sha256={p.name:digest(p) for p in paths},
          frequency_Hz=FREQUENCY_HZ,published_test_voltage_V=1.,published_low_Z_ohm=z,
          published_low_L_H=inductance,published_high_Z_ohm=46600.,
          published_high_L_H=7.5,assumed_leakage_H=LEAKAGE_H,low_copper_ohm=r,
          nominal_open_Z_ohm=baseline_z,nominal_open_A_per_V=1/baseline_z,
          published_open_A_per_V=1/z,series_L_upper_bound_H=z/abs(JW),
          conditional_shunt_ohm=1/g,conditional_terminal_Z_ohm=[fitted.real,fitted.imag],
          same_voltage_current_ratio=baseline_z/z,drive_AC_budget_W=transformer['drive_AC_budget_W'],
          loaded=states,scope='Conditional 1 kHz equivalent for the black–white winding. Magnitude alone does not identify '
          'the loss, phase, excitation dependence or broadband response. The rated-level calculation extrapolates the '
          '1 V admittance; this is a sensitivity calculation and cannot qualify the actual transformer.'))


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    for name in ('sic','diode','sheet'):
        parser.add_argument(name,type=Path)
    a=parser.parse_args()
    main(a.sic,a.diode,a.sheet)
