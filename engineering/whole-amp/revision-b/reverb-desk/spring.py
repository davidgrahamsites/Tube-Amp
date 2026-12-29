"""Compare a single series resistor with open and double-population faults."""
from itertools import product
from math import pi, sqrt, hypot, isclose
import re
from sources import REV, OFFER, read

def support(parts, body, bom):
    mounting = read(OFFER)
    old = mounting['physical']
    new = mounting['separate_mount']
    assert bom['mpn']==new['mpn']=='CPF3220R00FKEE6'
    assert old['native_footprint']==parts['R605']['package']==bom['package']
    assert parts['R605']['pins']==old['pins']=={'1':'DRIVER','2':'DRIVE_CAP'}
    assert parts['R605']['value']==bom['value']=='220'
    assert parts['C603']['pins']=={'1':'DRIVE_CAP','2':'TANK_IN'} and parts['C603']['value']=='2.2u'
    assert parts['NT630']['pins']=={'1':'DRIVE_REF','2':'GND','3':'PICKUP_REF'}
    assert parts['R606']['pins']['2']==parts['R607']['pins']['2']=='PICKUP_REF'
    holes = [float(d) for d in re.findall(r'\(drill ([.\d]+)\)',body)]
    assert holes == [old['hole_mm']]*2 == [.9,.9] and '(at 15.24 0)' in body
    assert new['initial_tolerance_percent']==1 and new['resistance_ohm']==220
    # Same assumed 0.10 mm hole allowance as the original support comparison.
    dim = new['dimensions_mm']
    clearance = holes[0]-.10-dim['lead_diameter_max']
    assert clearance<0 and old['land_pitch_mm']<dim['coated_end_to_end_max']
    return dict(board_pattern=bom['package'],separate_part=new['mpn'],hole_mm=holes[0],
                lead_max_mm=dim['lead_diameter_max'],clearance_mm=round(clearance,4),
                pad_pitch_mm=old['land_pitch_mm'],coated_limit_mm=dim['coated_end_to_end_max'],
                proposal=dict(leave_empty=['R605'],external_qty=1,endpoints=['DRIVER','DRIVE_CAP'],
                              resistance_ohm=220,support_approved=False))

def impedance():
    old = read(REV/'evidence/tank.json')
    dcr = 76.
    assumed = 600.
    nominal = sqrt(assumed**2-dcr**2)/(2*pi*1000)
    assert isclose(nominal,old['LI_H'],rel_tol=1e-11)
    control = next(r for r in old['ac'] if r['key']=='unshared')
    def ratio(r,c,l,f):
        w = 2*pi*f
        reactance = w*l-1/(w*c)
        return 1/hypot(r+dcr,reactance)
    check = ratio(220,2.2e-6,nominal,1000)*control['driver_V']['at_1k']
    error = check - control['coil_A']['at_1k']
    assert abs(error)<1e-6
    # Two separate 220 ohm resistors accidentally fitted on the same nodes are parallel.
    # All comparisons normalize to an ideal 1 V peak sine at DRIVER.
    rows = []
    for name,ohm in [('single',220),('parallel_fault',110),('alternate',1000)]:
        cases = []
        for rf,cf,lf in product((.99,1.01),(.95,1.05),(.5,1.,1.5)):
            r,c,l = ohm*rf,2.2e-6*cf,nominal*lf
            f = 1/(2*pi*sqrt(l*c))
            peak = ratio(r,c,l,f)
            assert isclose(peak,1/(r+dcr),rel_tol=1e-12)
            assert all(ratio(r,c,l,f*scale)<peak for scale in (.99,1.01))
            cases.append(dict(Hz=f,mA_per_V=peak*1000,at_1k_mA_per_V=1000*ratio(r,c,l,1000)))
        rows.append(dict(case=name,ohm=ohm,count=len(cases),
             resonant_Hz=[min(v['Hz'] for v in cases),max(v['Hz'] for v in cases)],
             worst_mA_per_V=max(v['mA_per_V'] for v in cases),
             max_at_1k_mA_per_V=max(v['at_1k_mA_per_V'] for v in cases),
             nominal_resonant_mA_per_V=1000/(ohm+dcr),short_bound_mA_per_V=1000/(ohm*.99)))
    increase = 100*(rows[1]['nominal_resonant_mA_per_V']/rows[0]['nominal_resonant_mA_per_V']-1)
    return dict(DCR_ohm=dcr,assumption_ohm_at_1k=assumed,assumed_H=nominal,
                nominal_resonant_Hz=1/(2*pi*sqrt(nominal*2.2e-6)),matched_1k_A=check,
                prior_1k_A=control['coil_A']['at_1k'],delta_nA=error*1e9,
                double_fit_increase_percent=increase,open_mA=0,branches=rows)
