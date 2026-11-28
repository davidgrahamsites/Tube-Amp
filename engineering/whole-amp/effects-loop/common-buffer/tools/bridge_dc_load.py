"""CB-026. Check steady mute current and reserve charging with the selected rectifier card."""
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import sys

import fixed_gain as gain
from vendor_bridge import DIODE_SHA, DIODE_SOURCE


def point(model, temp, bias, limit, channel):
    # A quiet AC port and the other bridge AC port have zero differential voltage.
    # Current splits between identical two-diode paths in a matched, unloaded bridge.
    net=f"""Mute bridge steady current
Vbank bias 0 {bias}
Rlimit bias after {limit}
Rchannel after hi {channel}
Dx1 hi center1 DI_US1G
Dx2 center1 0 DI_US1G
Dx3 hi center2 DI_US1G
Dx4 center2 0 DI_US1G
{model}
.temp {temp}
.end"""
    sp=gain.sp
    sp.cmd('destroy all')
    sp.load(net)
    sp.cmd('save i(vbank) v(center1)')
    sp.cmd('op')
    current=-sp.vector('i(vbank)')[0]
    # Conditional estimates use measured-at-load efficiency assumptions, not rated efficiencies.
    return dict(temp_C=temp,bias_V=bias,limit_ohm=limit,channel_ohm=channel,DC_A=current,
                diode_V=sp.vector('v(center1)')[0],raw_input_mA_at16V=1000*3.3*current/(16*.60*.85))


if __name__=='__main__':
    raw=Path(sys.argv[1]).read_bytes()
    assert sha256(raw).hexdigest()==DIODE_SHA
    card=raw.decode().split('.MODEL DI_US1G',1)[1]
    rows=[point('.MODEL DI_US1G'+card,t,b,r,ch) for t,b,r,ch in
          product((-25,25,85,125),(1.8,2,2.05),(2.2,3.3,4.7),(.08,.13))]
    (gain.MODULE/'results/bridge-dc-load.json').write_text(json.dumps(dict(
        diode_url=DIODE_SOURCE,diode_sha256=DIODE_SHA,fixed_buck_efficiency=.85,fixed_isolated_efficiency=.60,
        scope='Matched Si diodes with fixed fully-on SiC resistance; steady quiet mute only.',rows=rows),indent=1)+'\n')
