"""Independent resistor envelopes and extra midpoint capacitance. No circuit runs."""
from itertools import product

GRADE={
 'C2692823':(43200.,.1,10.),'C394543':(5100.,.1,10.),
 'C861486':(5490.,.1,25.),'C394535':(10000.,.1,10.),
 'C47115530':(10000.,.05,10.),'C2692805':(5490.,.1,10.),
 'C19702371':(2490.,.02,10.),'C19690953':(3000.,.02,5.),
 'C19703253':(3000.,.02,10.),'C2692804':(5600.,.1,10.)}
CASES={'R3':['C2692823'],'R4':['C394543'],'R5':['C861486'],'R6':['C394535'],
       'R6_precise':['C47115530'],'R5_ptfr':['C2692805'],'R5_wrong':['C2692804'],
       'R5_10_5':['C19702371','C19690953'],'R5_10_10':['C19702371','C19703253']}
EPS=.0088541878188


def span(ids,rise=60.):
    # Initial and TCR signs are separate for each physical resistor.
    values=[GRADE[s]for s in ids]
    nominal=sum(r for r,_,_ in values)
    init=sum(r*tol/100 for r,tol,_ in values)
    tcr=sum(r*t for r,_,t in values)/nominal
    drift=rise*tcr*1e-6*nominal
    bounds=[]
    for signs in product((-1.,1.),repeat=2*len(ids)):
        bounds.append(sum(r*(1+tol*signs[2*i]/100.)*(1+t*rise*signs[2*i+1]*1e-6)
                          for i,(r,tol,t)in enumerate(values)))
    return dict(ids=ids,nominal_ohm=nominal,initial_ohm=init,temperature_ohm=drift,
        nominal_weighted_ppm_K=tcr,additive_percent=100*(init+drift)/nominal,
        high_percent=100*(max(bounds)/nominal-1),worst_low_ohm=min(bounds),
        worst_high_ohm=max(bounds),cases=len(bounds))


def charge(geo):
    q=geo['trial']['two']['segments_mm'][0]
    dy=abs(q['path'][1][1]-q['path'][0][1])
    dx=abs(q['path'][1][0]-q['path'][0][0])
    assert dy==0 and dx>1.2
    area=2*1.2+(dx-1.2)*q['width']
    results=[dict(er=er,gap_mm=gap,pF=EPS*er*area/gap)
             for er,gap in [(4.,.22),(4.5,.2),(5.,.18)]]
    return dict(midpoint_area_mm2=area,plate_only=results,full_field_solved=False)


def compare(geo):
    results={k:span(ids)for k,ids in CASES.items()}
    delta=results['R5_wrong']['nominal_ohm']/results['R5']['nominal_ohm']-1.
    return dict(rise_K=60,series_results=results,wrong_delta_percent=100*delta,
        midpoint=charge(geo),post_solder_guaranteed=False,circuit_recomputed=False)
