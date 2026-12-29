"""Screen effective 1650HA tap models against the manufacturer's loaded response."""
import cmath
import json
import math

from check_loaded_return_mix import change
from check_speaker_resonance_load import SIM, SP, set_magnetics, winding_element

DCR = {4:.225, 8:.259, 16:.319}
# Read the 4 ohm solid trace separately from the overlapping 8/16 ohm traces.
# These comparison bands allow for graph reading and a lumped circuit approximation.
GRAPH = {
    4: dict(phase50=-38., gain50=(-1.07,-.68), phase20=(-16.5,-11.5), gain30=(-.32,.02)),
    8: dict(phase50=-20., gain50=(-.45,-.15), phase20=(-10.,-6.), gain30=(-.18,.08)),
    16:dict(phase50=-20., gain50=(-.45,-.15), phase20=(-10.,-6.), gain30=(-.18,.08)),
}


def response(hz,tap,lm,leakage,cap,dcr_scale=1.):
    jw=2j*math.pi*hz
    ratio=math.sqrt(6600/tap)
    copper=DCR[tap]*dcr_scale
    core=1/(1/(jw*lm)+1/(ratio**2*(tap+copper)))
    branch=core+jw*leakage
    port=1/(1/branch+jw*cap)
    return port/(6600+146.5*dcr_scale+port)*core/branch*tap/(tap+copper)/ratio


def fit(tap,cap,lm):
    band=GRAPH[tap]
    def phase(leak):
        return math.degrees(cmath.phase(response(50000,tap,lm,leak,cap)))
    lo,hi=0.,.09
    if not phase(hi)<=band['phase50']<=phase(lo):
        return dict(tap=tap,cap_pF=cap*1e12,accepted=False,reason='No positive leakage matches 50 kHz phase.')
    for _ in range(50):
        mid=(lo+hi)/2
        if phase(mid)>band['phase50']:
            lo=mid
        else:
            hi=mid
    leak=(lo+hi)/2
    reference=response(1000,tap,lm,leak,cap)
    points=[]
    for hz in (20,30,100,1000,10000,20000,30000,50000):
        h=response(hz,tap,lm,leak,cap)
        points.append(dict(hz=hz,gain_dB=20*math.log10(abs(h/reference)),phase_deg=math.degrees(cmath.phase(h))))
    by_hz={v['hz']:v for v in points}
    checks={k:a<=by_hz[f][term]<=b for k,f,term,(a,b) in (
        ('gain50',50000,'gain_dB',band['gain50']),('phase20',20000,'phase_deg',band['phase20']),
        ('gain30',30000,'gain_dB',band['gain30']),('low_phase',20,'phase_deg',(2.,6.)),
        ('gain20',20000,'gain_dB',(-.18,.10)))}
    checks['published_band']=all(abs(v['gain_dB'])<=1 for v in points if 30<=v['hz']<=30000)
    return dict(tap=tap,cap_pF=cap*1e12,lm_H=lm,leak_H=leak,accepted=all(checks.values()),checks=checks,points=points)


def with_winding(deck,fit_row,dcr_scale=1.):
    deck=set_magnetics(deck,(fit_row['lm_H'],fit_row['leak_H']))
    deck=winding_element(deck,'CPR',fit_row['cap_pF']*1e-12)
    lower,=[s for s in deck.splitlines() if s.startswith('RSLOW ')]
    assert lower.split()[1:3]==['TAP_CORE','OT_4'] and math.isclose(float(lower.split()[-1]),.225*dcr_scale)
    r8,=[s for s in deck.splitlines() if s.startswith('RSHIGH ')]
    assert r8.split()[1:3]==['SEC_HIGH','SPEAKER'] and math.isclose(float(r8.split()[-1]),.034*dcr_scale)
    upper8='.034' if dcr_scale==1 else r8.split()[-1]
    upper16='.060' if dcr_scale==1 else f'{.060*dcr_scale:.15g}'
    deck=change(deck,r8,f'RSHIGH SEC_HIGH tap8 {upper8}')
    hi=fit_row['lm_H']*(4-math.sqrt(8))**2/6600
    deck=change(deck,'KOT LPA LPB LSLOW LSHIGH 1',
                f'LS16 upper16 tap8 {hi:.16g}\nRS16 upper16 tap16 {upper16}\nKOT LPA LPB LSLOW LSHIGH LS16 1')
    load_node={4:'OT_4',8:'tap8',16:'tap16'}[fit_row['tap']]
    return change(deck,'RLOAD SPEAKER 0 8.0',f'Vselector {load_node} SPEAKER 0\nRLOAD SPEAKER 0 {fit_row["tap"]}')


def verify_terminals(deck,fit_row,dcr_scale=1.):
    lines=deck.splitlines()
    start=next(i for i,s in enumerate(lines) if s.startswith('RPA '))
    stop=next(i for i,s in enumerate(lines) if s.startswith('RSHIGH '))
    parts=lines[start:stop+1]
    assert all(any(row.startswith(n+' ') for row in parts) for n in ('LPA','KOT','RS16','RLOAD','RSLOW','CPR'))
    bench='1650HA differential source test\nVin drive 0 DC 0 AC 1\nRsource drive OT_PA 6600\nVreturn OT_PB 0 0\n.options cshunt=0 rshunt=1e18\n'+'\n'.join(parts)+'\n.end\n'
    SP.load(bench)
    largest=0.
    for point in fit_row['points']:
        hz=point['hz']
        SP.cmd(f'ac lin 1 {hz} {hz}')
        observed=complex(SP.vector('v(speaker)')[-1])
        expected=response(hz,fit_row['tap'],fit_row['lm_H'],fit_row['leak_H'],fit_row['cap_pF']*1e-12,dcr_scale)
        largest=max(largest,abs(observed/expected-1))
    SP.cmd('destroy all')
    SP.cmd('remcirc')
    assert largest<1e-6,('winding transfer',fit_row['tap'],fit_row['cap_pF'],largest)
    return largest


def family():
    reference=json.loads((SIM/'output-tap-interface.json').read_text())['response_based_small_signal_screen']
    return [fit(tap,c*1e-12,reference['magnetizing_H']) for tap in DCR for c in (10,25,50,75,100,125,150,175,200,225,250,275,300,325,350,400,450,500,550,600,650,700,750)]
