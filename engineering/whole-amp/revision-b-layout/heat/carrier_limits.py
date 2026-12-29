"""Rebuild the selected feed, headroom and regulator heat limits from each direct bank run."""
from pathlib import Path
import sys
from carrier_supply import Supply,POINTS,ADDED_MA,r,limits

PATH=r.E/'carrier-supply.json'


def diff(x,y):
    if isinstance(y,dict):
        return max((diff(x[k],z)for k,z in y.items()),default=0.)
    if isinstance(y,list):
        return max((diff(a,b)for a,b in zip(x,y,strict=True)),default=0.)
    if isinstance(y,(int,float)):return abs(x-y)
    assert x==y
    return 0.


def calculate(supply,i,ma,verify=True):
    result=supply.query(i,ma,verify)
    x=result['row']
    sel=supply.source['selection']
    original=supply.limits['rows'][i]
    current=supply.currents['rows'][i]
    amps=current['out_A'].copy()
    amps['U6']+=ma*.001
    load=dict(current,digest=x['digest'],out_A=amps,extra_U6_A=current['extra_U6_A']+ma*.001,
              raw_A=result['meter']['load_A'])
    for side,refs,raw in [('IP',['U4','U6'],'positive'),('IN',['U7'],'negative')]:
        total=sum(amps[k]+load['ground_A'][k]for k in refs)+load['other_raw_A'][raw]
        limits.require(total,load['raw_A'][side])
    z=r.J.feeds.down_select(x,*sel['installed_U4_ohm'],*sel['installed_U5_ohm'],sel['extra_series_ohm'],x['added_A'])
    rail=supply.limits['rails']
    assert abs(z['U5_V']-original['U5_V'])<1.e-9
    assert abs(z['U4_V']-original['U4_V']-(x['pos_V'][0]-original['positive_V'][0]))<1.e-9
    assert x['KCL_A']<1.e-5
    # Use the original accepted regulator contract only inside its input window.
    valid=(min(x['pos_V'])>=16 and max(x['pos_V'])<=27 and min(x['neg_magnitude_V'])>=17.5
            and max(x['neg_magnitude_V'])<=30 and x['rms_A']<=3.33 and z['U4_V']>=13 and z['U5_V']>=8)
    if valid:
        row=limits.row_check(x,z,load,rail,sel)
    else:
        row=dict(index=i,line_V=x['line_V'],mode=current['mode'],digest=x['digest'],positive_V=x['pos_V'],
                 negative_magnitude_V=x['neg_magnitude_V'],U4_V=z['U4_V'],U5_V=z['U5_V'])
    control=None
    if ma==0:
        assert valid
        meter=supply.meter['rows'][i]
        control=dict(regulator_max_abs=diff(original,row),rectifier_max_abs=diff(meter,result['meter']))
        assert max(control.values())<1.e-6,control
    return dict(**row,increment_mA=ma,reference_digest=result['deck']['before'],valid_input=valid,
           U6_out_A=amps['U6'],tap=x['tap'],path=x['path'],rms_A=x['rms_A'],KCL_A=x['KCL_A'],
           meter=result['meter'],control=control,precision_retries=result['retries'],
           positive_reserve_V=min(x['pos_V'])-16.,negative_reserve_V=min(x['neg_magnitude_V'])-17.5)


def summary(rows):
    out=dict(rows=len(rows),failed_input=sum(not r['valid_input'] for r in rows),
          min_positive_V=min(r['positive_V'][0]for r in rows),min_negative_V=min(r['negative_magnitude_V'][0]for r in rows),
          max_rms_A=max(r['rms_A']for r in rows),max_kcl_A=max(r['KCL_A']for r in rows),
          max_balance_A=max(r['meter']['charge_balance_A']for r in rows))
    if not out['failed_input']:
        out['upper_W']={k:max(z['upper_W'][k]for z in rows)for k in limits.JC}
        out['hot_C']={k:max(max(z['temperatures_C'][k].values())for z in rows)for k in limits.SINKS}
    return out


def assemble(supply):
    rows=[calculate(supply,i,m)for i in POINTS for m in ADDED_MA]
    assert len({(x['index'],x['increment_mA'])for x in rows})==len(rows)
    totals={str(m):summary([x for x in rows if x['increment_mA']==m])for m in ADDED_MA}
    return dict(inputs={**supply.inputs,Path(__file__).name:r.sha(Path(__file__))},
        hardware_verified=False,release=False,rows=rows,totals=totals,
        method='Repeat eight former extrema with zero, 25, 30 and 35 mA added only on U6. Recover the old input hash by restoring only the IP endpoint. Recheck both rail currents, all four regulator bounds, every rectifier and reservoir. Keep the separate 70 C lumped sink trial distinct from the assembly heat model. No load step or startup claim.')


if __name__=='__main__':
    data=assemble(Supply(Path(sys.argv[1])))
    if '--check'in sys.argv:assert r.read(PATH)==data
    else:r.dump(PATH,data)
    for ma,total in data['totals'].items():print(ma,total)
