"""Evaluate both shunted audio buses with the TI op amp and the selected K2 contacts."""
import numpy as np
from control import pwl, simulate
from motion import OPTICAL
from check_buffered_selector import selector_lines


def circuit(kind, plugged, resistance, profile, contacts, conductance):
    spec = {'quiet': ['0','0'], 'fault':['0','PWL(0 0 10m 320 120m 320)'],
            'live':[f'SIN(0 {amp} 1k)' for amp in (135,-135)]}[kind]
    lines=selector_lines(spec, contacts, channel_offset=.0035, independent_controls=True,
                         throw_ohm=resistance, contact_ohm=.1)
    # Replace CB-133's lumped NORMAL return load with the actual jack contact or a unity pedal fixture.
    lines.remove('Rnormal_load normal 0 1meg')
    lines.remove('Cnormal normal 0 500p')
    lines.pop()  # simulate() terminates the deck.
    ron, *_, coff, roff = OPTICAL[profile]
    lines += ['Vstate state 0 '+pwl(conductance),'Rreturn ret 0 1meg','Creturn ret 0 500p',
              f'Rjack normal ret {1e12 if plugged else .1}']
    if plugged:
        lines += ['Eped ped 0 send 0 1','Rpedout ped ret 1k']
    for bus in ('send','normal'):
        lines += [f'Bmute_{bus} {bus} 0 I=v({bus})*(v(state)/{ron}+{1/roff})',
                  f'Coff_{bus} {bus} 0 {coff}']
    return lines


def evaluate(kind, degrees, plugged, resistance, profile, contacts, edges, conductance, step):
    command_s=.025+degrees/360_000
    stop=command_s+.080
    lines=circuit(kind,plugged,resistance,profile,contacts,conductance)
    buses=['send','normal','ret']
    t,w=simulate(lines,stop,step,[f'v({b})' for b in buses]+['v(out_clean)','v(out_dirty)'])
    full = [tt for tt,x in conductance if x==1]
    attack, release = min(full),max(full)
    m=(t>=edges[0]-2e-6)&(t<=edges[-1]+.5e-3)
    plateau=(t>=attack)&(t<=release)
    metrics={}
    for b in buses:
        v=w[f'v({b})']
        def edge(t0,t1):
            g=np.arange(t0,t1,1e-6)
            return float(np.max(np.abs(np.interp(g+10e-6,t,v)-np.interp(g,t,v))))
        row={'contact_motion_peak_V':float(max(abs(v[m]))),
             'fully_muted_peak_V':float(max(abs(v[plateau]))),
             'attack_10us_V':edge(command_s,attack+.0002),
             'release_10us_V':edge(release,min(stop,release+OPTICAL[profile][5]+.0002)),
             'after_release_peak_V':float(max(abs(v[t>=release])))}
        if kind=='quiet':
            row['settled_offset_change_V']=float(abs(v[-1]-v[0]))
        metrics[b]=row
    return metrics
