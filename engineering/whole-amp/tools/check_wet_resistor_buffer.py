"""Check the dual recovery op amp with the revised output resistor and final wet contact closed."""
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from itertools import product
import json

from check_wet_output_heat import SIM, retry, test, wet_elements


def simulate(job, wet):
    freq, rail, temp, capacitance_corner, resistance = job
    args = (freq, 'final_only', rail, temp, capacitance_corner, 16.)
    try:
        return test(wet,*args,resistance_ohm=resistance), None
    except ValueError as exc:
        initial = dict(frequency_Hz=freq,state='final_only',rail_V=rail,temperature_C=temp,
                       passive_corner=capacitance_corner,drive_Vpk=16.,R616_ohm=resistance,error=str(exc))
        try:
            return retry(wet,initial,resistance_ohm=resistance)
        except ValueError as retry_error:
            return None, dict(initial=initial,unresolved=str(retry_error))


def main():
    wet, digest = wet_elements()
    bounds = json.loads((SIM/'wet-resistor-part.json').read_text())['resistance_bounds_ohm']
    jobs = product((82.4,1000.,20000.), (14.25,15.75), (25.,70.), (-1,1), bounds)
    with ProcessPoolExecutor(max_workers=3) as pool:
        completed = list(pool.map(partial(simulate,wet=wet), jobs))
    rows = [row for row,_ in completed if row is not None]
    unresolved = [detail for row,detail in completed if row is None]
    idle = {}
    for rail, temp in product((14.25,15.75), (25.,70.)):
        idle[rail,temp] = test(wet,1000.,'play',rail,temp,1,0.,resistance_ohm=bounds[0])
    for row in rows:
        rail, temp = row['rail_V'], row['device_temperature_trial_C']
        idle_power = idle[rail,temp]['package_power_balance_W']
        balance = row['package_power_balance_W']
        row['package_adjusted_W'] = max(balance,balance-idle_power+2*rail*.010)
    worst = max(rows,key=lambda row:row['package_adjusted_W'])
    cap = -1 if worst['C607_F']<1e-6 else 1
    finer = test(wet,worst['frequency_Hz'],'final_only',worst['rail_V'],worst['device_temperature_trial_C'],
                 cap,16.,360,worst['solver'],resistance_ohm=worst['R616_ohm'])
    assert abs(finer['package_power_balance_W']-worst['package_power_balance_W'])<.01
    record = dict(checkpoint='CB-332',hardware_verified=False,model_sha256=digest,
                  rows=rows,idle=list(idle.values()),recovery=[trial for row,trial in completed if row and trial],
                  unresolved=unresolved,
                  worst=worst,refined_worst=finer,estimated_junction_at_70C_C=70+71*worst['package_adjusted_W'],
                  scope='16 V peak at the spring recovery buffer input with the upstream K3 pole failed open. '
                        'TI OPAx134 macromodel, both sections of the OPA2134PA and a 1 ohm final contact. '
                        'Temperatures are electrical model trials. Package heat uses 5 mA max idle per amplifier, '
                        '71 K/W and a separate 70 °C local ambient assumption.')
    (SIM/'wet-resistor-buffer.json').write_text(json.dumps(record,indent=1,allow_nan=False)+'\n')
    assert not unresolved, f'{len(unresolved)} wet-output runs need further integration checks'


if __name__=='__main__':
    main()
