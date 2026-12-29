"""Complex linear response of two switching legs, shunt capacitors and a coupled T05 load."""
from dataclasses import dataclass
from math import pi, sin, sqrt
from typing import NamedTuple

RAIL = 15.
EDGE = 4e-9
TURNS = sqrt(250.)
LMAG = .1


@dataclass(frozen=True)
class Leg:
    L: float
    C: float
    choke: float
    switch: float

    @property
    def R(self):
        return self.switch + self.choke


class Winding(NamedTuple):
    low: float
    high: float
    leakage: float
    pF: int


def source(hz, order):
    x = pi * hz * EDGE
    return 2 * RAIL / (pi * order) * sin(x)/x


def harmonic(f, p, n, wire, point):
    """Solve with 1 V peak on each leg. Variables with no suffix are complex peak phasors."""
    s = 2j*pi*f
    zp, zn = p.R+s*p.L, n.R+s*n.L
    yp, yn = s*p.C, s*n.C
    assert point['hz']==f
    receive = complex(*point['receiver_per_V'])
    port_y = complex(*point['admittance_S']) + s*wire.pF*1e-12
    # The magnetizing inductor and the reflected high winding are in parallel.
    core_z = 1 / (1/(s*LMAG) + TURNS**2/(wire.high + 1/port_y))
    y = 1/(wire.low+s*wire.leakage+core_z)
    a, b = 1+yp*zp, 1+yn*zn
    denom = a*b + y*(a*zn+b*zp)
    vd = (b-a)/denom
    il = y*vd
    vp, vn = (1-zp*il)/a, (1+zn*il)/b
    ip, ine = (1-vp)/zp, (1-vn)/zn
    # Independent node balances and the transformer current relation.
    port = il*core_z*TURNS/(1+wire.high*port_y)
    ih = port*port_y
    assert max(abs(ip-vp*yp-il), abs(ine-vn*yn+il), abs(vp-vn-vd),
               abs(il-ih*TURNS-il*core_z/(s*LMAG))) < 1e-11
    # The common-to-differential input ratio does not depend on the terminating load.
    ratio = 2*(b-a)/(a+b)
    assert abs(vd-ratio*(a+b)/(2*denom)) < 1e-11
    loss = p.R*abs(ip)**2 + n.R*abs(ine)**2 + wire.low*abs(il)**2 + wire.high*abs(ih)**2
    error = (ip+ine).real - loss - port_y.real*abs(port)**2
    assert abs(error) < 2e-12
    return dict(vp=vp, vn=vn, common=(vp+vn)/2, winding=vd, ip=ip, ine=ine,
                cp=vp*yp, cn=vn*yn, low=il, high=ih, port=port, receiver=receive*port,
                ratio=ratio, watts_error=error)


def spectrum(f, orders, p, n, wire, points):
    amps = []
    for k in orders:
        scale = source(f*k,k)
        z = harmonic(f*k,p,n,wire,points[f*k])
        amps.append({key:scale*value for key,value in z.items()})

    def rms(key):
        return sqrt(sum(abs(a[key])**2 for a in amps)/2)

    def upper(key):
        return sum(abs(a[key]) for a in amps)

    i, j, cp, cn = map(rms, ('ip','ine','cp','cn'))
    choke = p.choke*i*i+n.choke*j*j
    switch = p.switch*i*i+n.switch*j*j
    coils = wire.low*rms('low')**2+wire.high*rms('high')**2
    assert abs(abs(amps[0]['common']) - abs((amps[0]['vp']+amps[0]['vn'])/2)) < 1e-12
    return dict(choke_Arms=[i,j], capacitor_Arms=[cp,cn], leg_upper_A=[upper('ip'),upper('ine')],
                common_Vrms=rms('common'), filter_ac_upper_V=max(upper('vp'),upper('vn')),
                winding_Vrms=rms('winding'), winding_1_Vpk=abs(amps[0]['winding']),
                low_Arms=rms('low'), high_Arms=rms('high'), port_Vrms=rms('port'),
                receiver_Vrms=rms('receiver'), receiver_1_Vpk=abs(amps[0]['receiver']),
                ratio_1=abs(amps[0]['ratio']) / source(f,1),
                choke_mW=1000*choke, switch_mW=1000*switch, winding_mW=1000*coils,
                leg_pair_mW=1000*(choke+switch),
                capacitor_pair_mW_per_mohm=cp**2+cn**2,
                capacitor_worst_mW_per_mohm=max(cp,cn)**2)
