"""CB-044. Compare actual rectifier voltage points and U4 series resistance at limiting cases."""
from itertools import product
from unittest.mock import patch
import json
import math
import multiprocessing
from bridge_charger_load import evaluate, envelope, thermal


def model(v5,v10):
    # Two forward test points, both represented at the SPICE reference temperature.
    # This is a curve fit, not a manufacturer's model or a guaranteed curve between points.
    nvt=1.05*8.617333262e-5*300.15
    rs=(v10-v5-nvt*math.log(2))/5
    saturation=5/math.expm1((v5-5*rs)/nvt)
    return f'.model rect D(Is={saturation:.12g} N=1.05 Rs={rs:.12g})'


def trial(spec):
    row,mode,profile,curve,series=spec
    curves={'25C_max_points':(.73,.85),'125C_max_points':(.61,.71),
            'cold_extra_150mV':(.88,1.00),'light_drop_sensitivity':(.45,.55)}
    source=envelope.deck
    def circuit(c,case,step):
        s=source(c,case,step)
        old='.model rect D(Is=10n N=1.8 Rs=0.05)'
        assert old in s
        return s.replace(old,model(*curves[curve])).replace('.save v(rawp)', '.save v(ac1) v(ac2) v(rawp)')
    heavy=row['heavy']
    # Two diodes per rail could leak. Upper data-sheet numbers apply at full rated reverse bias.
    leakage=row['leakage_A_each']+2*(.0045 if curve=='125C_max_points' else .0000035)
    args=('split',row['charger_input_A_each'],0,row['reservoir_uF'],mode,row['mains_V']/mode['selector_V'],
          row['regulation_factor'],profile,heavy,row['nominal_uF'],row['ESR_ohm'])
    with patch.object(envelope,'deck',circuit):
        r=evaluate(args,stop_s=6,max_step_s=20e-6,negative_charger_A=row['negative_charger_A'],
                   leakage_bound_A=leakage,u4_series_ohm=series)
    t=envelope.spice.vector('time')
    start=next(i for i,v in enumerate(t) if v>=5.8)
    peaks=[]
    for name in ('201','202','203','204'):
        current=envelope.spice.vector('@d'+name+'[id]')
        a,k=(('ac1','rawp'),('ac2','rawp'),('rawn','ac1'),('rawn','ac2'))[int(name)-201]
        va,vk=[envelope.spice.vector('v('+node+')') for node in (a,k)]
        d=[x-y for x,y in zip(va,vk)]
        i2=[i*i for i in current[start:]]
        peaks.append(dict(peak_A=max(current),repetitive_peak_A=max(current[start:]),
            repetitive_rms_A=math.sqrt(envelope.average(t[start:],i2)),
            reverse_V=max(-v for v in d),steady_conduction_W=envelope.average(t[start:],
                     [v*i for v,i in zip(d[start:],current[start:])])))
    return dict(r,curve=curve,U4_series_ohm=series,diodes=peaks)


if __name__=='__main__':
    ref=json.loads((thermal.MODULE/'results/guard-transformer.json').read_text())
    rows=json.loads((thermal.MODULE/'results/rail-power-budget.json').read_text())['refined']
    jobs=[]
    for row,curve,series in product(rows,('25C_max_points','125C_max_points','cold_extra_150mV','light_drop_sensitivity'),(6.8,10)):
        mode=next(m for m in ref['modes'] if any(abs(m['selector_V']*f-row['mains_V'])<.001 for f in (.9,1.1)))
        profile=next(p for p in ref['baseline']['profiles'] if p['name']==row['load'])
        jobs.append((row,mode,profile,curve,series))
    with multiprocessing.get_context('spawn').Pool(3) as pool:
        results=pool.map(trial,jobs)
    data=dict(part='STPS5H100B-TR',source='https://www.st.com/resource/en/datasheet/stps5h100.pdf',
        scope='Nine limiting CB039 cases; imposed forward curves, only heavy cases include extra leakage. '
              'No magnetic saturation, no reverse transient spikes or PCB thermal path.',rows=results)
    (thermal.MODULE/'results/schottky-bridge.json').write_text(json.dumps(data,indent=1)+'\n')
