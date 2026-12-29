"""Recalculate the two installed feeds before checking their headroom. Preserve every old limit flag."""
import sys
from feed_limits import *
sys.path.insert(0,str(L/'heat'))
import carrier_full as full
from carrier_full import r,check,limits,Supply
import carrier_35 as prior


def measure(supply,i,ma,verify):
    result=supply.query(i,ma,verify)
    x=result['row']
    s=supply.source['selection']
    original=supply.limits['rows'][i]
    current=supply.currents['rows'][i]
    assert not x['old'] and x['KCL_A']<1.e-5
    a=current['out_A'].copy()
    a['U6']+=ma/1000
    load=dict(current,digest=x['digest'],out_A=a,extra_U6_A=current['extra_U6_A']+ma/1000,
              raw_A=result['meter']['load_A'])
    for side,refs,raw in [('IP',['U4','U6'],'positive'),('IN',['U7'],'negative')]:
        total=sum(a[k]+load['ground_A'][k]for k in refs)+load['other_raw_A'][raw]
        limits.require(total,load['raw_A'][side])
    z=r.J.feeds.down_select(x,*s['installed_U4_ohm'],*s['installed_U5_ohm'],s['extra_series_ohm'],x['added_A'])
    limits.require(z['U4_V'],original['U4_V']+x['pos_V'][0]-original['positive_V'][0])
    limits.require(z['U5_V'],original['U5_V'])
    assert x['checks']['headroom']==(x['U4_input_V']>=13 and x['U5_input_V']>=8)
    assert set(x['checks'])=={'positive_voltage','negative_voltage','winding_current','headroom','U5_headroom'}
    flags=dict(x['checks'],headroom=z['U4_V']>=13 and z['U5_V']>=8)
    valid=(all(flags.values()) and min(x['pos_V'])>=16 and max(x['pos_V'])<=27
           and min(x['neg_magnitude_V'])>=17.5 and max(x['neg_magnitude_V'])<=30 and x['rms_A']<=3.33)
    if valid:
        installed=dict(x,checks=flags,U4_input_V=z['U4_V'],U5_input_V=z['U5_V'])
        row=limits.row_check(installed,z,load,supply.limits['rails'],s)
    else:
        row=dict(index=i,line_V=x['line_V'],mode=current['mode'],digest=x['digest'],positive_V=x['pos_V'],
              negative_magnitude_V=x['neg_magnitude_V'],U4_V=z['U4_V'],U5_V=z['U5_V'])
    direct=dict(**row,increment_mA=ma,reference_digest=result['deck']['before'],valid_input=valid,
        U6_out_A=a['U6'],tap=x['tap'],path=x['path'],rms_A=x['rms_A'],KCL_A=x['KCL_A'],
        meter=result['meter'],control=None,precision_retries=result['retries'],
        positive_reserve_V=min(x['pos_V'])-16.,negative_reserve_V=min(x['neg_magnitude_V'])-17.5)
    if x['checks']['headroom'] or not valid:
        ref=check.calculate(supply,i,ma,True)
        assert ref.keys()==direct.keys() and check.diff(direct,ref)<1.e-9
    return dict(**direct,old_feed=dict(U4_V=x['U4_input_V'],U5_V=x['U5_input_V'],checks=x['checks']),
                installed_flags=flags)
