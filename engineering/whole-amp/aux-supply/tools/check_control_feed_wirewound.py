"""Compare the Vishay AC03 room-temperature screen with the U4 load and short."""
from hashlib import sha256
import json
from math import expm1, exp
from pathlib import Path
from unittest.mock import patch

import protected_input_short as faults
from check_board_feed_split import fault_cases, summarize
from check_control_feed_resistance import check_limits, RESULTS, read

OHMS = 3.3
P70 = 2.5
FRONT_S = 100e-6


def energy_until(row, t):
    """Integral of I squared from fault onset through the first limiting interval."""
    step = faults.DELAY_S
    i0, limit = row["initial_feed_A"], row["clamp_A"]
    rc = sum(row["feed_ohm"])*row["local_cap_F"]
    if t <= step:
        return i0**2*t
    dt = t-step
    d = i0-limit
    return i0**2*step + limit**2*dt - 2*limit*d*rc*expm1(-dt/rc) - .5*d**2*rc*expm1(-2*dt/rc)


def pulse(rows):
    measurements=[]
    for row in rows:
        i0,limit = row["initial_feed_A"],row["clamp_A"]
        rc = sum(row["feed_ohm"])*row["local_cap_F"]
        front_end = limit + (i0-limit)*exp(-(FRONT_S-faults.DELAY_S)/rc)
        resistance = max(row["feed_ohm"])
        # After FRONT_S the ideal limit current decreases to its asymptote and
        # the capacitor then discharges into the same resistors after latch-off.
        front_J = resistance*energy_until(row,FRONT_S)
        last_t = faults.DELAY_S + faults.LATCH_S
        i_at_latch = limit+(i0-limit)*exp(-faults.LATCH_S/rc)
        end_J = resistance*(energy_until(row,last_t) + i_at_latch**2*rc/2)
        assert abs(end_J-max(row["resistor_energy_J"])) < 1e-12
        measurements.append(dict(initial_V=i0*resistance,initial_W=i0**2*resistance,
                                 first_100us_J=front_J,highest_tail_W=front_end**2*resistance))
    return {k:max(m[k] for m in measurements) for k in measurements[0]}


def package(low_room,high_room,rows):
    # Treat 1,000-hour change at room temperature, then warm the wire from
    # its reference temperature. Entire stated temperature interval includes room.
    low = (low_room*.95-.1)*(1-.008)
    high = high_room*1.05+.1
    with patch.object(faults,"installed",lambda r,sign: low if sign == -1 else high):
        shocks = fault_cases((OHMS,OHMS))
    return dict(room_one_ohm=[low_room,high_room],installed_pair_ohm=[2*low,2*high],
                steady=check_limits(rows,2*low,2*high),
                faults=summarize(shocks),pulse=pulse(shocks))


def main():
    base = RESULTS/"control-feed-resistance.json"
    rows = read(base.name)["records"]
    cases={"as_marked":package(OHMS*.95,OHMS*1.05,rows),
           "screened":package(3.30,3.40,rows)}
    selected=cases["screened"]
    assert selected["steady"]["passed"]==len(rows)
    assert selected["pulse"]["first_100us_J"] < 3.3
    assert selected["pulse"]["highest_tail_W"] < P70
    paths=[Path(__file__),base,Path(faults.__file__),Path(__file__).with_name("check_board_feed_split.py"),
           Path(__file__).with_name("check_control_feed_resistance.py")]
    record=dict(checkpoint="CB-485",hardware_verified=False,part="AC03000003308JAC00",
        lcsc="C1369138",manufacturer="https://www.vishay.com/docs/28730/ac_ac-at_ac-ni.pdf",
        limits=dict(front_interval_s=FRONT_S,single_short_pulse_graph_lower_J_per_ohm=1,
                    chart_value_at_nominal_R_greater_than_J=OHMS,ambient_for_continuous_rating_C=70,
                    continuous_rating_W=P70,wire_TCR_ppm_per_K=[-80,-10],temperature_rise_K=[0,100],
                    endurance_fraction=.05,endurance_absolute_ohm=.1),
        scope="Rated hot resistance from the measured room interval, endurance allowance and published winding TCR. Each resistor is screened separately. Single latched fault on the original stiff source with 1 or 2 uF locally. Published short-pulse energy and voltage and subsequent power checked separately. Preheating, extra wiring energy, reset cadence, regulator cooling and installed temperature await physical evidence.",
        cases=cases,input_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in paths})
    (RESULTS/"control-feed-wirewound.json").write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")
    for name,result in cases.items(): print(name,result)


if __name__=="__main__":
    main()
