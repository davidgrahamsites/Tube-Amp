"""CB-058/059. Size a secondary PA cooling path and bound resistor-film loading."""
from itertools import product
from math import exp, log, sqrt
import json
from pathlib import Path

RESULTS=Path(__file__).resolve().parents[1]/'results'


def read(name):
    return json.loads((RESULTS/(name+'.json')).read_text())


def cooling(heat):
    pa=max(x['PA_W'] for x in heat)+.8
    strap=.060/(391.1*.020*.001)
    rows=[]
    for air,contact,fin,other in product((60,70),(1,1.5),(4,5),(None,12,20,40)):
        sink=fin if other is None else 1/(1/fin+1/other)
        case=air+pa*(contact+sink)
        rows.append(dict(air_C=air,interface_K_W=contact,fin_K_W=fin,
                         independent_tray_path_K_W=other,case_C=case,below_trip=case<76))
    return dict(PA_with_reserve_W=pa,max_case_to_air_at_60_K_W=16/pa,strap_only_K_W=strap,
                allowance_for_joints_and_tray_at_20_K_W=20-strap,rows=rows)


def resistors(heat):
    # For one worst high resistor all its companions may be low. Using the
    # minimum total resistance independently is conservative for current sharing.
    max_w=max(x['bank_W'] for x in heat)
    nominal=16*137+4*133
    low=nominal*.985
    high_part=137*1.015
    share=high_part/low
    imax=max(read('guarded-cutoff')['limit_range_mA'])/1000
    cap=read('local-reservoir')['full_max_uF']*1e-6
    faults=[]
    for voltage in (160,320,350):
        for resistance in (low,nominal*1.015):
            final=imax*resistance
            tau=resistance*cap
            # Direct connection of the charged rail to the resistor load bounds
            # a bypass around the PA output and both blocking capacitors.
            vlimit=sqrt(.4/high_part)*resistance
            duration=0 if voltage<=vlimit else tau*log((voltage-final)/(vlimit-final))
            check=final+(voltage-final)*exp(-duration/tau)
            assert duration==0 or abs(check-vlimit)<1e-8
            extra_energy=high_part/resistance**2*tau*(2*final*(voltage-final)+(voltage-final)**2/2)
            faults.append(dict(extra_energy_above_guarded_steady_J=extra_energy,
                min_repeat_s_at_general_mean=extra_energy/(.4-imax**2*high_part),
                initial_part_V=voltage*high_part/resistance,initial_V=voltage,total_ohm=resistance,cap_uF=cap*1e6,
                tau_s=tau,initial_part_W=(voltage/resistance)**2*high_part,
                seconds_above_general_mode=duration,stored_energy_J=.5*cap*voltage**2))
    return dict(nominal_ohm=nominal,mpn_137='MMB02070D1370BB200',mpn_133='MMB02070D1330BB200',
        largest_AC_part_W=max_w*share,guard_max_A=imax,guarded_steady_part_W=imax**2*high_part,
        general_mode_W=.4,general_max_film_C=125,total_error_pct=.1+25e-4*105+.6,
        persistent_320V_unguarded_total_W=320**2/low,guarded_step=faults)


if __name__=='__main__':
    rows=read('output-resistor-heat')['rows']
    assert len(rows)==54
    for name,result in [('pa-tray-path',cooling(rows)),('output-film-bank',resistors(rows))]:
        (RESULTS/(name+'.json')).write_text(json.dumps(result,indent=1)+'\n')
