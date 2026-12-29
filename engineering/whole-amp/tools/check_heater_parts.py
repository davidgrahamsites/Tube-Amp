"""Screen actual 60 V rectifiers and 16 V reservoirs with a loaded 372JX."""
import json
from concurrent.futures import ProcessPoolExecutor

from check_five_volt_heater_feed import AMP, check

CAPS = {33000:('LGY1C333MELC35',.00217,4.),47000:('LGY1C473MELC45',.00260,4.7)}


def evaluate(job, *, winding_corner=None):
    nominal, line, overloaded, uf, temp, esr = job
    high = None
    if overloaded:
        groups = json.loads((AMP/'simulation/limited-output-range.json').read_text())['groups']
        w = next(g['rows'][0]['simulation']['final'] for g in groups if g['kind']=='overload'
                 and g['nominal_V']==120 and g['rows'][0]['simulation']['pickup_mVpk']==100)
        high = {key:sum(w[side][key+'_mA'] for side in 'ab')/1000 for key in ('plate','screen')}
    # Fit 5/10 A inferred from the specified 10/20 A upper points, using
    # the same exponential-plus-series law as the parent fixture.
    import math
    nvt = 1.05*8.617333262e-5*300.15
    rs = (.14-nvt*math.log(2))/10
    v10 = {'25C':.60,'cold':.70,'125C':.56}[temp]
    diode = (v10-nvt*math.log(2)-5*rs,v10)
    leakage = .095 if temp=='125C' else .000350
    name, cap_leak, ripple = CAPS[uf]
    extra = winding_corner or {}
    r = check((nominal,line,2 if overloaded or line<1 else 0,True,2.e-5),bank_F=uf/1e6,
              fast_rectifier=diode,leakage_A=leakage+cap_leak,bank_esr=esr,output_currents=high,
              turns_factor=.98 if line<1 else 1.02, **extra)
    return dict(upper_overload_currents_A=high,capacitor=name,esr_ohm=esr,temperature_case=temp,
                cap_ripple_limit_A=ripple*(.90 if nominal==120 else .88),**r)


if __name__ == '__main__':
    jobs = [(n,line,over,uf,temp,esr) for n,line,over in [(220,.9,False),(220,.9,True),(120,1.1,False)]
            for uf in CAPS for temp in ('25C','cold','125C') for esr in (.012,.045)]
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(evaluate,jobs))
    dest = AMP/'simulation/heater-parts.json'
    dest.write_text(json.dumps(dict(checkpoint='CB-240',rectifier='STPS10L60D',
                diode_sheet='https://www.st.com/resource/en/datasheet/stps10l60.pdf',
                capacitor_sheet='https://www.nichicon.co.jp/products/pdfs/lgy.pdf',
                rows=rows,hardware_verified=False),indent=1)+'\n')
