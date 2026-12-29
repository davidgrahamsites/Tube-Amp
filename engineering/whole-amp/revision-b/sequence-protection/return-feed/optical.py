"""Reduced T05 optical path. The detector delay and gate clamp are trial parameters."""
def deck(d):
    # Model U10 as the specified path current. A forced bypass connects VP
    # directly to IREF. Sweep a fixed LED drop from zero to 6 V. No diode temperature model.
    fault='1' if d['bypass'] else '0'
    limit=d['trip_mV']
    lag=d['delay_us']
    r=d['R_ohm']
    rail=d['rail_V']
    low=d['clamp_ohm']
    return f"""J2 optical path with latched overcurrent
Vraw raw 0 {rail}
Vva va 0 {rail}
Vlamp pilot 0 PWL(0 0 100u 0 100.1u {fault} 610u {fault} 610.1u 0)
Bsource raw iref I={d['path_A']:.12g}*(1-v(pilot))*(v(run)>0.25)
Sfault raw iref pilot 0 contact
.model contact sw(Ron=.001 Roff=1e12 Vt=.5 Vh=.05)
Rleak iref 0 1e10
Rsh iref sensed {r:.12g}
Rbank sensed link {d['bank_ohm']:.12g}
Vopt link anode {d['forward_V']}
Sstop anode 0 run 0 sink
.model sink sw(Ron=.001 Roff=1e12 Vt=.245 Vh=.005)
Vref h 0 1
Btrip read 0 V=(v(iref,sensed)>{limit:.12g}m)
* Delay line. The source is ideal. Terminate the delay line in 1 kohm.
Tlag read 0 delayed 0 Z0=1k TD={lag}u
Rterm delayed 0 1k
Strap h mem delayed 0 latch
.model latch sw(Ron=60 Roff=1e12 Vt=.5 Vh=.05)
Cmem mem 0 1n ic=0
Rmem mem 0 1e9
R187 va run 99k
C123 run 0 {d['nF']}n ic={rail}
Sclamp run 0 mem 0 active
.model active sw(Ron={low} Roff=1e12 Vt=.5 Vh=.05)
Bother raw 0 I={d['rest_A']:.12g}+(v(va,run)/99000)
.options reltol=.00005 abstol=1p method=gear
.end
"""
