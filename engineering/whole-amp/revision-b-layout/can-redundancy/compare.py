"""Compare the verified shapes with narrower lines and adverse registration, analytically."""
import json,sys,math
from pathlib import Path
from bank import HERE,E,digest,read,REFERENCE,OFFSET,guard
from opens import CANS,ROWS


def tally(data):
    metrics={}
    for group,entries in data['trials'].items():
        both=one=neither=0
        local=0
        for key,record in entries.items():
            present=[bool(record[r])for r in CANS]
            if all(present):both+=1
            elif any(present):one+=1
            else:neither+=1
            local+=all(ROWS[j][0]in record[r]for j,r in enumerate(CANS))
        metrics[group]=dict(cases=len(entries),both_keep_a_path=both,one_loses_all=one,
            neither_retains_a_path=neither,both_keep_own=local)
    return metrics


def compare():
    guard()
    prior=read(E/'opens.json')
    fixed=read(E/'native.json')
    new=read(E/'rotated-native.json')
    failures=read(E/'rotated-opens.json')
    fit=read(OFFSET/'evidence/checks.json')['geometry']
    assert prior['prior']==fixed['earlier']==new['reference']==REFERENCE
    assert prior['refilled']==fixed['native']==new['fixed']
    choices={}
    for key,d in new['route'].items():
        public={'measured_center_mm':[d['anode_mm'],d['slot_mm']], 'widths':{}}
        for width in [.30,.32,.40]:
            pad=d['anode_mm']+(.4-width)/2
            slot=d['slot_mm']+(.4-width)/2
            public['widths'][str(width)]=dict(width_mm=width,pad_mm=pad,slot_mm=slot,
                native_check=width==.4,nominal_spare_mm=min(pad-5.5,slot-1),
                after_010_mm=min(pad-5.5,slot-1)-.1,
                each_adverse_mm=[pad-5.5-.1,slot-1-.1])
        choices[key]=public
    old=prior['connection_graph']['previous']
    before=prior['connection_graph']['branch']
    assert tally(before)==tally(failures)
    assert failures['summary']['trace']['lost']==[]
    r=prior['demand']['rho_ohm_mm2_m']*new['route']['tilt']['length']/1000/(.4*fixed['foil_mm'])
    current=prior['demand']['cases']['600']['one_short_A']
    selected=read(E/'wide-032.json')
    control=read(E/'wide-040.json')
    for entry in [selected,control]:
        assert entry['reference']==new['native']and entry['drc_exit']==0
        assert entry['net_hashes']['GND']==new['hashes']['GND']
    constant=prior['demand']['rho_ohm_mm2_m']*new['route']['tilt']['length']/(.8*.030*.4)
    return dict(fixed_sha256=fixed['native'],tilt_sha256=new['native'],
        selected_sha256=selected['native'],control_sha256=control['native'],route_sensitivity=choices,
        comparisons=dict(long_constant_040_mohm=constant,wide_032=selected['metrics'],wide_040=control['metrics']),
        selected=selected['tallies'],control=control['tallies'],
        original=tally(old),tilt=tally(failures),vertical_harness_mm=fit['under_cable'],
        upper_band_mm=fit['low_height'],bleed_current_600V_1_short_A=current,
        rotated_80C_ohm=r,rotated_600V_drop_V=r*current,rotated_600V_W=r*current**2,
        release=False,operation_authorized=False,hardware_verified=False)


if __name__=='__main__':
    result=compare()
    dst=E/'decision.json'
    if sys.argv[1:]==['--record']:dst.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    else:assert result==read(dst)
    print('Selected',result['selected_sha256'])
