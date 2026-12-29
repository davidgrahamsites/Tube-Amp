"""Model the high-voltage cutoff command. Keep the audio JFET fixture separate."""
from math import isfinite

ON_OHM=12.5
OFF_SIEMENS=1.e-12
STEP_S=.002


def conductance(q):
    if not isfinite(q) or not 0<=q<=1:
        raise ValueError('Need a normalized command in the closed interval from zero to one')
    return OFF_SIEMENS+q**3/ON_OHM


def ramp(net):
    line='Scut cb482sw aftercut cutcmd 0 switch_pre'
    assert net.splitlines().count(line)==1
    model='Bcut cb482sw aftercut I=V(cb482sw,aftercut)*(1e-12+V(cutcmd)^3/12.5)'
    return net.replace(line+'\n',model+'\n')
