"""Candidate with a separate MUTE priority detector. All quantities use SI internally."""
from itertools import product
from math import exp,log
import paths as p

INJECTION=2*(178000.+43200.)
RP=34800.+5110.
FAST=2e-6
FAST_R=33000.
FAST_P=2*34800.
EXCESS=.20
AUX=102000.+43200.


def mute_sense():
    # MUTE_CMD with an additional comparator output through INJECTION.
    # Falling maximum uses an output as high as supply plus 0.20 V.
    rows=[]
    ref=p.ref()
    for a,b,r,x in product(p.pair(10000.),p.pair(143200.),p.pair(3300.),p.pair(INJECTION)):
        q=p.par(r,x)
        f=(1/(a+b)+1/x)/(1/r+1/x+1/(a+b))
        h=a*q/(a+b+q)
        z=p.par(q,a+b)
        lag=p.S*(p.CW*h+p.CS*f*z)
        bias=EXCESS*z/x
        trip=(ref['low_trip_V']-lag-bias)/f
        high=p.MIN*1e6/(1e6+a)*q/(p.par(a,1e6)+b+q)
        low=p.V*33./(a+33.)*q/(p.par(a,33.)+b+q)+(p.V+EXCESS)*q/x
        rows.append(dict(min_high_V=high,low_V=low,min_trip_V=trip,min_ready_us=trip/p.S*1e6,
            min_high_margin_mV=(high-ref['high_trip_V'])*1e3,positive_lag_mV=lag*1e3,
            bias_mV=bias*1e3,min_input_V=-p.S*(p.CW*h+p.CX*z)))
    return p.extrema(rows)


def static(r,n):
    # The fourth comparator loads SDZ through a divider. At DC its effective
    # resistance shares the service spread. At AC its 20 pF is separate.
    rows=[]
    for b,pull in product(p.pair(p.POS),p.pair(r)):
        g=p.par(pull,1e7)
        v=(p.MIN-.25-b*(p.INPUT+p.STRAY))*g/(b+g)
        vf=(p.V+b*(p.INPUT+p.STRAY))*pull/(b+pull)
        vl=p.par(pull,p.SHUNT/n)*(p.INPUT+p.STRAY+.25/b)
        rows.append(dict(min_high_V=v,high_V=vf,low_V=vl,
            min_supported_uA=((p.MIN-.25-2.)/b-2./g)*1e6))
    return p.extrema(rows)


def guarded_mute():
    # One-way fall from settled high. Overbound wire and pin charge separately.
    # Inside the high interval an upper comparison uses y(t) <= V(t)+0.20.
    # Max positive excess before shunt is at its latest possible activation.
    s=static(RP,2)
    gate=mute_sense()['min_trip_V']
    rail=gate-(p.COMP+FAST)*p.S
    t=(p.V-rail)/p.S
    f=min(p.pair(RP))/(min(p.pair(RP))+max(p.pair(p.POS)))
    fmax=max(p.pair(RP))/(max(p.pair(RP))+min(p.pair(p.POS)))
    tau=p.par(max(p.pair(RP)),max(p.pair(p.POS)))*p.CP[1]
    reduction=f*p.S*(t-tau*(1.-exp(-t/tau)))
    kick=2*p.KICK/p.CP[0]
    start=s['high_V']+EXCESS*fmax-reduction+p.V*p.CX/p.CP[0]
    v=start+kick
    i=p.INPUT+p.STRAY+p.CX*p.S
    extra=i+.25/min(p.pair(p.POS))
    end=p.decay(start,rail/p.S,p.CP[1],extra,p.SHUNT/2,p.LIMIT*2)+kick
    lower=-i*(p.SHUNT/2+FAST/p.CP[0])-kick
    return dict(rail_at_on_V=rail,elapsed_us=t*1e6,ramp_relief_V=reduction,
        activation_high_V=v,activation_excess_V=v-rail,end_high_V=end,low_V=lower,
        min_headroom_mV=1000*min(.3+rail-v,.3-end,.3+lower))


def guarded_sd():
    # Omit the sense divider's helpful loading. Allow a separate 2 V sense-node
    # ceiling through 102k and count that charge only after the shunt turns on.
    rail=p.detector('sdz')['min_trip_V']-p.S*(FAST+p.COMP)
    kick=2*p.KICK/p.CP[0]
    cap=p.CP[1]
    high=static(43200.,2)['high_V']
    start=high+EXCESS*43200./(p.POS*.99)+p.CX*p.V/p.CP[0]
    i=p.INPUT+p.STRAY+p.CX*p.S
    ret=2./min(p.pair(p.POS))
    extra=i+.25/min(p.pair(p.POS))+ret
    lower=-(i+ret)*(p.SHUNT/2+FAST/p.CP[0])-kick
    end=p.decay(start,rail/p.S,cap,extra,p.SHUNT/2,p.LIMIT*2)+kick
    return dict(high_V=start+kick,rail_at_on_V=rail,activation_excess_V=start+kick-rail,
        low_V=lower,end_high_V=end,min_headroom_mV=1000*min(.3-end,.3+lower))


def steady():
    # Loose upper bound on DC source burden. Helpful conductance is ignored.
    # R13 charges both the MUTE comparator divider and the PLAY contact.
    branches=dict(j4=22000.,j5=10000.,ref=p.RREF,mode=146500.,sdz=181300.,
            drv=p.POS/3,slow_gate=p.POS+p.GATE_RETURN,
            fast_gate=(FAST_R+FAST_P)/4,priority=INJECTION)
    # Allow 1 uA per gate and 1 uA extra total for the detector bias.
    load={key:p.V/(r*.99)for key,r in branches.items()}
    load.update(comparator=40e-6,other=6e-6)
    fault=p.V/99000.
    total=sum(load.values())
    ceiling=6.70
    pulse=(ceiling+.3)/990.
    return dict(branches_mA={k:i*1000 for k,i in load.items()},
        open_fault_mA=total*1e3,low_fault_mA=(total+fault)*1e3,
        open_fault_mW=total*p.V*1e3,low_fault_mW=(total+fault)*p.V*1e3,
        r13_mW=load['j5']*p.V*1e3,r10_mW=load['j4']*p.V*1e3,
        reference_mW=2.525*load['ref']*1e3,tlv_idle_mW=p.V*load['comparator']*1e3,
        output_peak_mA=(p.V+.3)*1e3*(2/(.99*FAST_R)+1/(p.POS*.99)),
        resistor_peak_mA=pulse*1e3,resistor_peak_mW=pulse**2*990.*1e3,
        fet_load_line_mW=ceiling**2/3960.*1e3,pin_cap_energy_nJ=.5*ceiling**2*p.CP[1]*1e9,
        jfet_mW_85C=225.-(85.-25.)*1.8,rt_mW_85C=100.*(155.-85.)/85.,
        bypass_nominal_mA=100e-9*p.S*1e3,bulk_nominal_A=2*100e-6*p.S,
        open_wire_excess_V=1.01*22000.*p.S*p.CW)


def startup():
    # From an uncharged pin after all comparators are valid at a settled supply.
    drive=static(RP,2)['min_high_V']
    tau=p.par(1.01*RP,1.01*p.POS)*p.CP[1]
    return dict(mute_charge_from_0_us=tau*log(drive/(drive-2.))*1e6,
        unpowered_bound=False,auto_restart_permitted=False,stable_inputs_required=True)


def proposed():
    return dict(detectors=dict(mode=p.detector('mode'),sdz=p.detector('sdz'),mute=mute_sense()),
       pin_loads=dict(mode=static(p.GND,1),sdz=static(p.par(43200.,AUX),2),mute=static(RP,2)),
       fast=p.gate(FAST_R,FAST_P),slow=p.gate(),mute_fall=guarded_mute(),sdz_fall=guarded_sd(),dc=steady(),startup=startup())
