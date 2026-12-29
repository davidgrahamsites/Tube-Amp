"""Check named reversals, drawing pin labels, terminations and plug confusion separately."""
from copy import deepcopy
from math import sqrt,isclose
from pinlist import inputs,match,evaluate,read,E,M,H,S,json

def negative():
    pins=inputs()
    match(pins)
    outcomes=[]
    # Includes all connector slots, even unused contacts.
    for k,nodes in pins.items():
        for n in nodes:
            clone=deepcopy(pins)
            clone[k][n]='wrong'
            try:match(clone)
            except (ValueError,AssertionError):outcomes.append(k+'.'+n)
            else:raise ValueError('Unexpected acceptance '+k+'.'+n)
    cases=[('JM031','1','FX_SEND'),('JR2','2','GND'),('JR3','2','GND'),('JR7','4',''),
           ('JM036','3','GND'),('JR5','3','GND'),('JM902','3','PEDAL_RETURN'),
           ('JC021','3','CTRL_RAW'),('JR6','1','COIL_REV'),('JP009','1','HEAT_A'),
           ('JP021','1','B_SCREEN'),('JP023','2','SCREEN_LIMITED'),('J4','SN','GND')]
    for k,n,z in cases:
        bad=deepcopy(pins)
        bad[k][n]=z
        try:match(bad)
        except (ValueError,AssertionError):continue
        raise ValueError((k,n,z))
    reflected=[]
    for k in ('JR6','JM902','JC021','JR7','JC034','JP027','JM903','JR1','JR2','JR3','JR5'):
        bad=deepcopy(pins)
        n=len(pins[k])
        bad[k]={str(i):pins[k][str(n+1-i)] for i in range(1,n+1)}
        try:match(bad)
        except (ValueError,AssertionError):reflected.append(k)
        else:raise ValueError('Wire-entry reversal went undetected at '+k)
    return dict(rejected=outcomes,targeted=cases,reflections=reflected)


def wire():
    c=read(H/'connector-contract.json')
    v=read(H/'wire-candidates.json')
    spec=c['wire_tool_limits']
    g=[spec['insulation_diameter_min_mm'],spec['insulation_diameter_max_mm']]
    t=v['outside_diameter_tolerance_mm']
    results=[]
    for r in v['candidates']:
        lo,hi=r['nominal_od_mm']-t,r['nominal_od_mm']+t
        ok=r['awg'] in spec['awg'] and g[0]<=lo and hi<=g[1]
        assert ok==r['expected_dimension_screen']
        results.append(dict(gauge=r['awg'],min_mm=lo,max_mm=hi,within_gauge_and_OD=ok))
    assert sum(r['within_gauge_and_OD'] for r in results)==1
    # Keep the old one-to-one rule as a negative control for the Alpha assignment.
    assert c['candidate']['pot_terminal_to_cavity']==dict(zip('123','123'))
    from pot_ends import LUGS
    assert {k for k,v in LUGS.items() if v==(1,2,3)}=={'RV7','RV602'}
    # Separate high-current leads. Resistance in ohms per km equals milliohms per meter.
    runs=[]
    for mm,r20 in [(1.5,13.3),(2.5,7.98)]:
        for length in (.25,.35,.60):
            copper=2*length*r20*(1+.00393*60)
            runs.append(dict(area_mm2=mm,one_way_m=length,hot_pair_mohm=copper,
                remaining_heater_mohm=20-copper,
                voltage_drop_mV_at_3p1815_A=copper*3.1815))
    return dict(gauge_mm=g,low_signal=results,heater_pairs=runs,
                contact_force_must_exceed_N=spec['24awg_pull_force_min_n'])


def ratings():
    aux=read(M/'aux-bank-connector-parts.json')['electrical']
    r=aux['phoenix_catalog_contact_resistance_ohm']
    peak=aux['max_charging_peak_A']
    energy=r*aux['max_first_100ms_A2s']
    assert isclose(energy,aux['predicted_contact_heat_J_first_100ms_at_catalog_resistance'])
    assert isclose(peak*r,aux['predicted_peak_drop_V_at_catalog_resistance'])
    speaker=read(S/'speaker-selector-candidate.json')
    assert [a['schurter_lug'] for a in speaker['wiring']]==['3','2','1','5',None]
    selector=read(S/'mains-selector-part.json')
    assert selector['outcome_counts']['incompatible winding connections if supplied']==13
    assert selector['normal']['120']['closed_terminal_pairs']==[[2,1],[4,3],[10,9],[12,11],[18,17],[20,19],[26,25],[28,27]]
    assert selector['normal']['220']['closed_terminal_pairs']==[[2,5],[4,7],[10,13],[12,15],[18,21],[20,23],[26,29],[28,31]]
    high=629.2*1.02*1.1
    # Only scales open-circuit voltage. No mains transient or magnetic saturation included.
    return dict(max_winding_A=aux['max_winding_rms_A'],charge_peak_A=peak,charge_drop_V=peak*r,
        charge_heat_J=energy,red_pair_RMS_V=high,red_pair_peak_V=high*sqrt(2),
        ac_630_V_within=high<=630,selector_pairs={k:v['closed_terminal_pairs'] for k,v in selector['normal'].items()},
        selector_lugs=speaker['wiring'],speaker_25W=[dict(ohms=z,rms_A=sqrt(25/z),sine_peak_A=sqrt(50/z),
        contact_W=25/z*speaker['published_contact_resistance_ohm_less_than']) for z in (4,8,16)])


def check():
    data=evaluate()
    assert json.loads(json.dumps(data))==read(E/'wire-map.json')
    assert data['contact_count']==180 and data['empty_count']==20
    assert sum(z['block'] for z in data['possible_swaps'])==146
    scope='Simulated conductor substitutions. Physical fit, crimp, withstand, temperature, surge and continuity remain open.'
    check=dict(hardware_verified=False,scope=scope,negative=negative(),wire=wire(),ratings=ratings())
    (E/'wire-screens.json').write_text(json.dumps(check,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
    print('Rejected',len(check['negative']['rejected']),'single contact substitutions and',len(check['negative']['targeted']),'named errors plus',len(check['negative']['reflections']),'complete reversals')
    return check

if __name__=='__main__':check()
