"""Audit the separate pin currents, mixer limits, and cold-rail controls."""
from pathlib import Path
import json

BASE=Path(__file__).resolve().parents[1]
AUX=BASE.parents[1]/'aux-supply'


def read(name, folder=BASE):
    return json.loads((folder/'results'/f'{name}.json').read_text())


def main():
    loss=read('charger-loss')
    assert len(loss['rows'])==90 and len(loss['refined'])==4
    get=lambda d:next(r for r in loss['rows'] if r['temp_C']==125 and r['setpoint_V']==2.075
                      and r['storage_scale']==1 and r['reverse_window_us']==d)
    assert get(0)['floor_after_loss_us']>1000 and get(1)['floor_after_loss_us']<.2
    blocker=read('passive-blocker')
    assert len(blocker['rows'])==72 and len(blocker['reverse_op'])==12
    assert next(r['reverse_A'] for r in blocker['reverse_op'] if r['temp_C']==25 and r['reverse_V']==15)>.00015
    reg=read('regulator-bank')['rows']
    assert len(reg)==128
    start=[r['measurements'] for r in reg if r['mode']=='startup']
    assert len(start)==32 and all(.02<r['ready']<.085 and r['endv']>2.04 for r in start)
    shorts=[r['measurements'] for r in reg if r['mode']!='startup']
    assert .16e-6<max(r['qreverse'] for r in shorts)<.18e-6
    assert max(r['outreverse'] for r in shorts)<.09 and max(r['feedreverse'] for r in shorts)>7
    upper=read('regulator-bias')['rows']
    assert len(upper)==81 and all(r['completed'] for r in upper)
    assert all(abs(r['gain_dB'])<=.5 and r['thd_pct']<=1 for r in upper if r['fixture']=='audio')
    assert max(r.get('event_peak_V',r.get('quiet_peak_V',0)) for r in upper)<.7
    mixer=read('integrated-charger')['rows']
    assert len(mixer)==48 and all(r['passed']==1 and r['residual_V']<=1 for r in mixer)
    assert max(abs(r['residual_V']-r['prior_ngspice_V']) for r in mixer if r['mode']=='control')<.004
    optical=read('optical-ready')
    assert sum(r['permit_play'] for r in optical['truth_table'])==1
    assert .11<optical['conditional_raw_A']<.115
    cold=read('cold-reservoir',AUX)
    assert len(cold['rows'])==1152 and len(cold['refined'])==18
    assert max(r['steady_drift_V'] for r in cold['early_examples'])>.8
    assert any(not r['passed'] and r['nominal_uF']==44000 for r in cold['refined'])
    power=read('rail-power-budget',AUX)
    large=[r for r in power['rows'] if r['nominal_uF']==44000]
    assert len(power['rows'])==1152 and len(large)==576 and all(r['passed'] for r in large)
    assert len(power['refined'])==9 and all(r['passed'] for r in power['refined'])
    assert 17.504 < min(r['negative_magnitude_V']['min'] for r in power['refined']) < 17.505
    assert all(any(not r['passed'] for r in power['rows'] if r['nominal_uF']==cap) for cap in (22000,30000,36000))
    islands=read('regulated-island')['rows']
    assert len(islands)==164 and all(r['completed'] for r in islands)
    audio=[r for r in islands if r['fixture']=='audio']
    assert len(audio)==56 and all(abs(r['gain_dB'])<=.5 for r in audio)
    assert sorted(r['target_Vpk'] for r in audio if r['thd_pct']>1)==[42.7,85,135]
    assert all(r['charger_pair_pF']==[20,20] for r in audio if r['thd_pct']>1)
    for r in islands:
        key={'finite':'mixer_residual_V','charged':'quiet_peak_V','burst':'event_peak_V'}.get(r['fixture'])
        if key:
            assert r[key]<=1
    assert sum(r.get('quiet_peak_V',0)>.7 for r in islands)==1
    assert sum(r.get('event_peak_V',0)>.7 for r in islands)==3
    led=read('ready-overvoltage')
    assert sum(r['led_enabled'] for r in led['settled_logic'])==1
    assert 2.97 < led['min_feed_for_recommended_on_V'] < 2.98
    assert led['max_fault_current_mA']<8 and led['max_fault_LED_power_mW']<14
    trials=read('bridge-pedestal')['rows']
    groups={(r['pedestal_top_kohm'],r['pedestal_arm_kohm']) for r in trials}
    assert len(trials)==24 and len(groups)==6 and all(r['completed'] for r in trials)
    assert all(max(r['thd_pct'] for r in trials if (r['pedestal_top_kohm'],r['pedestal_arm_kohm'])==g)>1 for g in groups)
    print('Verified charger-short currents, optical logic, cold-rail failures and both mixer solvers.')


if __name__=='__main__':
    main()
