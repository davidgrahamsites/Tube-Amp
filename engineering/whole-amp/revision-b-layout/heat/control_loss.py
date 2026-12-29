"""Calculate standby, protection and energized relay losses. Keep event energy separate."""
from positions import doc


def logic(s):
    # This is an independent upper-rail bias test, not a second load on the auxiliary model.
    for legs,v in [(('R220','R221'),12.6),(('R222','R223'),12.6),(('R227','R228'),5.25),
                   (('R323','R324'),5.25)]:
        i=v/sum(s.r(k) for k in legs)
        for k in legs:s.amp(k,i,'Upper rail across the nominal two-resistor divider. Ignore pin current.','bias')
    i=(12.6-2.5)/s.r('R226')
    s.amp('R226',i,'Feed the 2.5 V reference from 12.6 V.','bias')
    s.put('U212',2.5*i,'bias','Use the whole reference feed current. Ignore the comparator input current.',i)
    a=s.drive['out_A']['U5']+s.drive['ground_A']['U5']
    s.put('U210',.25*a*a+12.6*.0034,'trial','Test a 0.25 Ω path plus a separate 3.4 mA input allowance. Exclude faults.',
          a,path_ohm=.25,allowance_A=.0034)
    s.volts('R224',1.,'Use the nominal 1 V ILIM bias.','bias')
    s.put('R229',0.,'inactive','No recovery feedback through D212 until a trip. Exclude reverse leakage.')
    for ref,rail,microamps in [('U211',12.6,400.),('U1',5.25,40.),('U2',5.25,40.),
                               ('U301',5.25,10.),('U302',5.25,10.),('U3',5.25,6.5)]:
        q=1.e-6*microamps
        extra={'U301':5.25/101000.,'U302':(5.25-.75)/820.}.get(ref,0.) if s.heavy else 0.
        s.put(ref,rail*q+.5*extra,'trial',
              'Apply a static data sheet current at the trial rail. Add 0.5 V times any held relay drive. Exclude switching and reset loads.',
              q+extra,rail_V=rail,static_uA=microamps,output_A=extra)
    for k in ('Q201','Q202','R230','R231','R232','R233','D212'):
        s.put(k,0.,'inactive','Open discharge path in normal operation. Exclude leakage. Review fault energy separately.')
    for n in [301,311]:
        for k in ('D'+str(n),'D'+str(n+1),'R'+str(n+2),'R'+str(n+3)):
            s.put(k,0.,'inactive','No input clamp conduction or steady CMOS input current in this trial.')
        i=5.25/11000.
        for k in ('R'+str(n),'R'+str(n+1)):
            s.amp(k,i,'Closed remote control at 5.25 V. Check this state independently.')
    for k in ['R321','R322']:
        s.volts(k,5.25,'Independent held-low check. The active steady state should dissipate less.')
    for k in ['R325','R326']:
        s.volts(k,5.25 if s.heavy else 0.,'Assume high relay permission for the three-coil load.')


def relays(s):
    # The expansion trial energizes three coils independently of the selected input channel.
    relay=12.6/864. if s.heavy else 0.
    for k in ('K1','K2','K3'):
        s.put(k,relay**2*864.,'trial','Coil only. Use 12.6 V and 864 Ω when energized. Exclude contacts and release.',
             relay,ohm=864.,energized=s.heavy)
    for k in ['D331','D332','D333','D341','D342','D343','R343','R344','R680','R681']:
        s.put(k,0.,'inactive','No steady flyback current. Use the separate release energy check.')
    s.amp('Q1',2*relay,'Test 50 mΩ for the two-coil switch. Exclude switching loss.','trial',.05)
    for k in ('R331','R332'):
        s.amp(k,5.25/101000 if s.heavy else 0.,'Test the steady 5.25 V gate pull-down path.')
    base=(5.25-.75)/820 if s.heavy else 0.
    shunt=.75/2200 if s.heavy else 0.
    s.amp('R341',base,'Use 0.75 V at the base and 5.25 V drive when on.')
    s.amp('R342',shunt,'Use 0.75 V at the base when on.')
    s.put('Q2',.2*relay+.75*(base-shunt),'trial','Test 0.2 V collector drop and 0.75 V base drop.',relay)
    s.external('R234',0.,'inactive','External 2.7 Ω discharge resistor. Normal path open. See the stuck-switch test.')


def events():
    k=doc('k3-high')
    q=doc('breaker')
    d=doc('dump')
    limits=q['bounds']
    rows=k['samples']
    # Do not repeat individual maxima as a simultaneous operating point.
    transients={}
    for channel,refs in [('local',['R680','R681']),('remote',['R343','R344'])]:
        # D341 is at the K3 coil. D342 is on Power and Control.
        transients[channel]=dict(parts=refs,
            per_resistor_peak_W=max(x[channel]['peak_per_resistor_W'] for x in rows),
            per_resistor_J=max(x[channel]['per_resistor_J'] for x in rows))
    for label,field in [('Q2','switch_event_J'),('D343','TVS_event_J'),('K3','coil_J')]:
        transients[label]=dict(J=max(x[field] for x in rows))
    return dict(coil=transients,k3_limit_failures=k['failures'],k3_samples=len(rows),
          breaker_trial=limits,breaker_rows=len(q['faults']),stuck=d['stuck'],
          controlled_pulse=[z['summary'] for z in d['groups']],
          hardware_verified=False,release=False)


def add(s):
    logic(s)
    relays(s)
