"""Test the reset-driver load and its residual permission while logic voltage is low."""
from itertools import product
import json

import numpy as np
from control import TOOLS, driver, sp


def sweep(temp, pulldown):
    lines=driver('0',reset_gate=True,reset_signal='0',base_pulldown=pulldown)
    lines[lines.index('.temp 25')]=f'.temp {temp}'
    sp.load('\n'.join(lines+['.end']))
    try:
        sp.cmd('dc vreset 0 5.25 .01')
        v=np.array(sp.vector('v(reset_driver)'))
        led=np.array(sp.vector('vled#branch'))*1000
        load=-np.array(sp.vector('vreset#branch'))*1000
        def required(level):
            return float(v[np.flatnonzero(led>=level)[0]])
        return dict(temperature_C=temp,base_pulldown_ohm=pulldown,
                    reset_for_0p4mA_V=required(.4),reset_for_3mA_V=required(3.),
                    led_at_2V_mA=float(np.interp(2.,v,led)),led_at_3p84V_mA=float(np.interp(3.84,v,led)),
                    reset_load_mA_at_5V=float(np.interp(5.,v,load)))
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def main():
    rows=[sweep(*case) for case in product((-25,25,70,85),(47000,2200,1800))]
    selected=[row for row in rows if row['base_pulldown_ohm']==1800]
    assert all(row['led_at_2V_mA'] < .4 and row['led_at_3p84V_mA'] > 5 for row in selected)
    assert any(row['led_at_2V_mA'] > 3 for row in rows if row['base_pulldown_ohm']==2200)
    result=dict(checkpoint='CB-149',earlier_pulldown_ohm=47000,selected_pulldown_ohm=1800,model='Complementary transistor permission stage with ideal powered comparator and generic semiconductor models. The 50 ohm source includes the load pulled from the reset pin.',
                proof_voltage_V=3.84,rows=rows)
    (TOOLS.parent/'review/selector-mute-permission.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
