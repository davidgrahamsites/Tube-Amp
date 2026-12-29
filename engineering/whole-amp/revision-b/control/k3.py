"""Bound the K3 base drive, release and clamp loads with both return paths present."""
from itertools import product
from math import log
from pathlib import Path
import sys
import json
import numpy as np

REV=Path(__file__).resolve().parents[1]
W=REV.parent
sys.path.insert(0,str(W/'tools'))
import check_reverb_flyback as old

CONFIG=json.loads((W/'control-switching/contract.json').read_text())['coil']
BASE=json.loads((W/'simulation/reverb-coil-release.json').read_text())['timing']
BASE=[r for r in BASE if r['clamp_V']==0]
ORIGINAL=json.loads((W/'simulation/reverb-flyback.json').read_text())
PEAK=max(r['initial_A'] for r in BASE)
RAIL=max(CONFIG['voltage_V'])
COMMAND=.0001
QBOUND=100e-9
R341=820
R342=2200
DAMPNET={
  'both':(2,2), 'D341 open':(0,2), 'D342 open':(2,0),
  'local resistor short':(1,2), 'remote resistor short':(2,1),
  'suppressor open':(2,2), 'suppressor and D342 open':(2,0),
  'both open':(0,0)
}


def pull(candidate,charge=QBOUND,feed=R341):
    # Unpowered logic output. Conservative extraction with no active sink credit.
    bleed=candidate*1.02
    floor=bleed*20e-6
    extract=(.55-floor)/bleed
    delay=charge/extract+bleed*4e-9*log((.55-floor)/(.30-floor))
    base=(3.8-1.1)/(feed*1.02)-1.1/(candidate*.98)
    carry=PEAK/base
    held=5.25/(feed*.98)+.0001
    audio=json.loads((W/'simulation/return-contact-drive.json').read_text())['dc']['held_logic_additional_A']
    hold=176e-6*(4.6-3.3)/(.030+audio+held)
    return dict(R341=feed,R342=candidate,minimum_base_A=base,forced_beta=carry,floor_V=floor,
        extraction_A=extract,stored_charge_C=charge,tail_s=delay,hold_s=hold,
        held_branch_upper_A=held,max_R341_W=5.25**2/(feed*.98),
        nominal_R342_peak_bound_W=1.1**2/(candidate*.98),worst_Q2_on_W=.4*PEAK+1.1*5.25/(feed*.98))


def analytic():
    selection=[pull(4700,feed=1000),pull(2200,feed=1000)]+[pull(r) for r in (4700,3300,2700,2200,1800,1500,1200)]
    worst=ORIGINAL['worst']['trip_to_settled_trial_s']
    for row in selection:
        row['trial_s']=worst+row['tail_s']
        row['room_s']=.025-row['trial_s']
        row['max_storage_C']=QBOUND+row['room_s']*row['extraction_A']
        row['within_screen']=row['forced_beta']<10 and row['room_s']>0 and row['hold_s']>.005
    chosen=pull(R342)
    assert abs(selection[0]['trial_s']-.02512955558)<1e-9
    dc=[]
    for a,t,v in product((.9,1.1),(-25,23,70),CONFIG['voltage_V']):
        ratio=1+.00393*(t-23)
        winding=960*a*ratio
        available=(v-.4)*winding/(winding+CONFIG['wire_resistance_screen_ohm'])
        dc.append(dict(T_C=t,R_ohm=winding,rail_V=v,max_A=v/winding,
                       scaled_pickup_V=9*ratio,coil_V=available,room_V=available-9*ratio))
    assert min(row['room_V'] for row in dc)>0
    matrix=[]
    for b in BASE:
        for path,(a,c) in DAMPNET.items():
            ratio=sum(1/k for k in (a,c) if k)
            for floor in ((None,) if path.startswith('suppressor') else (14.4,16.)):
                # Put the whole cable inductance in series with the field for a slow envelope.
                ref=dict(b,L_H=b['L_H']+max(CONFIG['wire_inductance_screen_H']))
                if ratio:
                    electrical=old.release(ref,820*.98/ratio,floor)
                else:
                    # Both open. The voltage-limiting path alone carries the field current.
                    i=np.geomspace(b['dropout_trial_A'],b['initial_A'],2049)
                    electrical=float(np.trapezoid(ref['L_H']/(b['coil_ohm']*i+floor-b['rail_V']),i))
                result=electrical+COMMAND+.003+.002+chosen['tail_s']
                matrix.append(dict(path=path,floor_V=floor,electrical_s=electrical,settled_s=result,
                     row=BASE.index(b),margin_s=.025-result))
    # A shorted diode leaves the pair in parallel with the coil during pickup.
    # Recheck base margin with the additional steady load.
    shorted_A=PEAK+RAIL/(1640*.98)
    fault=dict(collector_A=shorted_A,forced_beta=shorted_A/chosen['minimum_base_A'],
               shorted_diode_forced_gain_below_ten=shorted_A/chosen['minimum_base_A']<10,
               steady_per_resistor_W=RAIL**2/(4*820*.98))
    return selection,dc,matrix,fault


if __name__=='__main__':
    s,d,rows,f=analytic()
    print([(p['R342'],round(p['forced_beta'],2),round(p['trial_s']*1000,3)) for p in s])
    print(len(rows),min(r['margin_s'] for r in rows),f)
