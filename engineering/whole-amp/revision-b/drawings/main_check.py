"""Check Main component trials against the issued XML. Keep the external connections explicit."""
from pathlib import Path
import json
import sys
from math import isclose
from sources import REV
from package_check import check
from main_parts import FILMS,AXIAL


def seats(spec,row,shapes):
    _,mpn,value,pitch,length,width,height,wire,error,drill=spec
    assert row['mpn']==mpn and row['value']==value
    a,b=sorted(shapes[row['package']],key=lambda p:p['number'])
    assert all(q['hole_mm']==[drill,drill] for q in [a,b])
    assert isclose(b['at_mm'][0]-a['at_mm'][0],pitch) and b['at_mm'][1]==a['at_mm'][1]
    # Provisional total diameter reduction, relative hole-to-hole error and incoming pitch limits.
    reduction=.10
    pair=.10
    incoming=.10
    reserve=drill-reduction-wire-pair
    gap=reserve-incoming
    assert gap>=.08
    assert error is None or reserve-error<0
    return dict(mpn=mpn,ref=row['ref'],pitch_mm=pitch,body_max_mm=[length,width,height],lead_max_mm=wire,
              factory_pitch_error_mm=error,hole_mm=drill,diameter_loss_mm=reduction,pair_allowance_mm=pair,
              allowed_error_mm=incoming,factory_margin_mm=None if error is None else round(reserve-error,5),
              screened_margin_mm=round(gap,5),bending_space_each_mm=round((pitch-length)/2,4) if error is None else None)


def study(folder):
    out=check(folder,'main')
    p={r['ref']:r for r in out['parts']}
    absent=sorted(r for r in p if not p[r]['package'])
    assert absent==['C2','J3','J4','JM906','JM907','R151'],absent
    def require(r,nets,order=None):
        order=order or range(1,len(nets.split())+1)
        assert {str(k):n if n!='-' else '' for k,n in zip(order,nets.split(),strict=True)}==p[r]['pins'],r
    coil=[1,4,6,8,9,11,13,16]
    require('K1','+12V INPUT_STOP CL_IN DR_IN CL_G2 DR_G2 GND COIL_CH',coil)
    require('K2','+12V PEDAL_SEND SEL_SEND_CLEAN SEL_SEND_DIRTY SEL_NORMAL_DIRTY SEL_NORMAL_CLEAN PEDAL_NORMAL COIL_CH',coil)
    require('JM902','PEDAL_SEND GND PEDAL_NORMAL GND PEDAL_RETURN')
    require('JM903','+15V GND -15V')
    require('J4','GND - PEDAL_RETURN PEDAL_NORMAL',['S','SN','T','TN'])
    require('J3','GND PEDAL_SEND',['S','T'])
    require('U901','- FX_FB FX_IN -15V - FX_LV_GAIN_OUT +15V -')
    require('U900','CLN_BUF CLN_BUF CLN_IN -15V DRT_IN DRT_BUF DRT_BUF +15V')
    for j in ['JM031','JM044']:require(j,'CLEAN_OUT')
    for j in ['JM907','JM901']:require(j,'PA_RETURN_TO_MIX GND')
    require('JM036','MIX_OUT GND -')
    require('JM906','FX_LV_GAIN_OUT GND')
    require('R909','FX_TRIM FX_FB')
    require('RV901','FX_TRIM GND GND')
    for ref in ('C150','R31'):require(ref,'OT_4 NFB_NODE')
    require('R150','PRES_STOP PRES_TOP')
    require('R151','OT_4 DAMP')
    require('C151','DAMP GND')
    checks=[seats(info,p[r],out['packages']) for info in FILMS+AXIAL for r in info[0].split()]
    assert len(checks)==28
    assert p['R31']['mpn']=='MBB02070C1003FC100'
    assert len(p)==166 and sum(len(a['pins']) for a in p.values())==313
    out.update(seats=checks,unassigned=absent,scope='Match all assigned package pins. Check selected holes assuming centered straight wire pairs. No finished fit, bends, insulation or solder qualification. Check all pitch readings with their uncertainty. None of these dimensions authorize PCB work.')
    (REV/'evidence/main-packages.json').write_text(json.dumps(out,allow_nan=False,indent=1,ensure_ascii=False)+'\n')
    print(len(p)-len(absent),'assigned,',len(checks),'seats,',len(absent),'holds')


if __name__=='__main__':study(Path(sys.argv[1]))
