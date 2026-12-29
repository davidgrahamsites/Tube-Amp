"""Choose drawing widths and priority. Preserve limits and keep the copper review open."""
from centers import Path,read,HERE
from math import hypot

BUSES={'CTRL_AC1':4.6,'CTRL_AC2':4.6,'BRIDGE_POS':4.6,'BRIDGE_NEG':4.6,
    'CTRL_RAW':2.8,'NEG_RAW':1.6,'NEG_RETURN':1.2,
    'U4_FEED_MID':2.8,'U4_FILTERED_IN':2.8,'U5_FEED_MID':2.8,'U5_FILTERED_IN':2.8,
    'DUMP_D':2.0,'U5_OUT':1.2,'U5_LOCAL':1.2,'BRK_OUT':.8,'+5V':.8,'+12V':.8,
    'HV_A':.9,'HV_B':.9,'HV_MID_A':.9,'HV_MID_B':.9,
    'B_RECT':.9,'B_RAW':.9,'B_SCREEN':.9,'B_PRE':.5,'B_EARLY':.5,
    'PRE_HEAT_A':.8,'PRE_HEAT_B':.8,'HREF':.8,'COIL_REV':.8,'COIL_CH':.8}
QUIET={'DRV_FB','REC_FB','REC_IN','TANK_OUT','SUM','SUM_INV','OTA_MINUS','OTA_IO','OUT_FB',
       'NFB_NODE','FX_LV_GAIN_OUT','INPUT','CL_IN','DR_IN','FIVE_FB','U4_SET','U6_SET','U3_SENSE'}


def section(tag,name,params,pts,plan):
    low=params['floor']
    w=max(low,BUSES.get(name,0),.7 if params['level']=='bias' else .3)
    if tag=='power' and name in ('+12V','+5V','BRK_OUT'):
        w=low
    width=plan.get('widths',{}).get(name,w)
    assert width>=low,(name,width,low)
    # Longest span and how many ends must pass through the same area.
    span=max((hypot(p[0]-q[0],p[1]-q[1]) for p in pts for q in pts),default=0)
    rank=10
    if params['air']>=2.5:rank=2
    if name in QUIET:rank=4
    if width>=1.5:rank=1
    if name in ('GND','+15V','-15V','+12V','+5V'):rank=12
    if name in plan.get('first',[]):rank=-100+plan['first'].index(name)
    return width,(rank,span,name)
