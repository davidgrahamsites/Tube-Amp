"""Retain the revised rectifier cases. Recompute only the resistive drop and heat terms."""
import json
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import auxiliary as base
import check_control_feed_wirewound as ac
from check_board_feed_split import fault_cases,summarize
from split_regulator_sinks import JC

def cement(low,high):
    # SQP10A, +/-300 ppm/K. Use 25 C resistance and +/-130 K for a working bound.
    return 2*(low*.95-.05)*(1-.039),2*(high*1.05+.05)*(1+.039)


DATA=base.REV/'evidence/auxiliary.json'


def package(room):
    low,high=room
    lo=(.95*low-.1)*.992
    hi=1.05*high+.1
    with patch.object(ac.faults,'installed',lambda r,sign:lo if sign<0 else hi):
        faults=fault_cases((low,low))
    return dict(room_ohm=room,pair_ohm=[2*lo,2*hi],faults=summarize(faults),
          pulse=ac.pulse(faults),fault_rows=faults)


def down_select(r,lo,hi,five_low,five_high,series,run):
    i=r['max_feed_A']
    u4=r['U4_input_V']+i*(base.HIGH-hi)
    # Use the larger of both input currents for any increase of heat.
    # The branch is regulated in these rows. Any downstream drop invalidates this reuse.
    extra=i*i*max(0,base.LOW-lo)
    # Guard the older 5% and 8% endpoints with the largest inferred feed current.
    i5=(11.4-r['U5_input_V'])/(18.2*1.08)
    u5=11.4-i5*(five_high+series)
    # Rebound the loss from the original U5 feed using the previous least tolerance.
    more=i5*i5*max(0,18.2*.95-five_low) if series else 0.
    powers=[dict(w,U4=w['U4']+extra,U5=w['U5']+more) for w in r['watts']]
    thermal={s:{k:max(base.junctions(w,s)[k] for w in powers) for k in JC} for s in base.OPTIONS}
    passed=all(v for k,v in r['checks'].items() if k!='headroom')
    return dict(case=r['case'],line_V=r['line_V'],tap=r['tap'],path=r['path'],empty=r['empty'],digest=r['digest'],
       U4_V=u4,U5_V=u5,source=run,logic_A=i5,max_R803_W=i5*i5*five_high/2,extra_U5_W=more,max_feed_A=i,one_resistor_W=i*i*hi/2,extra_U4_W=extra,heat=thermal,
       checks={s:passed and u4>=13. and u5>=8. and max(t.values())<=97. for s,t in thermal.items()})


def sweep(source):
    original=[r for r in source if not r['old']]
    variants=[('3.30 screened',[3.3,3.40]),('3.30 unscreened',[3.135,3.465]),
        ('3.00 unscreened',[2.85,3.15]),('3.00 screened',[2.95,3.05]),
        ('2.70 screened',[2.65,2.75])]
    snapshots=[]
    archive={}
    selected=[]
    for name,pair in variants:
        result=package(pair)
        lo,hi=result['pair_ohm']
        archive[name]=result
        for variant,low,high,series in [('18.2 original',18.2*.92,18.2*1.08,0.),
                   ('8.2 AC03',2*(8.10*.95-.1)*.992,2*(8.32*1.05+.1),.25),
                   ('8.2 marked',*cement(8.2*.95,8.2*1.05),.25),
                   ('8.2 screened',*cement(8.10,8.30),.25)]:
            rows=[down_select(x,lo,hi,low,high,series,x['added_A']) for x in original]
            if name=='3.00 screened' and variant=='8.2 screened':
                selected=rows
            describe={opt:dict(passed=sum(x['checks'][opt] for x in rows),
                maximum_C={k:max(x['heat'][opt][k] for x in rows) for k in JC}) for opt in base.OPTIONS}
            x=dict(pair=name,U5=variant,installed_U4_ohm=[lo,hi],installed_U5_ohm=[low,high],extra_series_ohm=series,
               count=len(rows),minimum_U4_V=min(r['U4_V'] for r in rows),minimum_U5_V=min(r['U5_V'] for r in rows),
               max_U4_one_W=max(r['one_resistor_W'] for r in rows),max_U5_one_W=max(r['max_R803_W'] for r in rows),
               peak_U4_A=max(r['max_feed_A'] for r in rows),peak_U5_A=max(r['logic_A'] for r in rows),cooling=describe)
            snapshots.append(x)
            if variant=='8.2 screened':
                print(name,*[round(i,5) for i in [x['minimum_U4_V'],x['minimum_U5_V'],max(describe['target']['maximum_C'].values()),max(describe['coupled']['maximum_C'].values()),result['faults']['peak_before_limit_A']]],describe['target']['passed'])
    return dict(snapshots=snapshots,faults=archive,selected=selected)


def main():
    source=json.loads(DATA.read_text())
    checks=[r for r in source['rows'] if not r['old']]
    assert len(checks)==464
    for r in checks:
        old=down_select(r,base.LOW,base.HIGH,18.2*.92,18.2*1.08,0.,.008)
        assert abs(old['U5_V']-r['U5_input_V'])<1e-8
        for opt in base.OPTIONS:
            for k in JC:
                assert abs(old['heat'][opt][k]-r['heat'][opt][k])<1e-8
    comparison=sweep(checks)
    old=ac.read('control-feed-wirewound.json')['cases']['screened']
    assert comparison['faults']['3.30 screened']['faults']==old['faults']
    result=dict(hardware_verified=False,source_hash=sha256(DATA.read_bytes()).hexdigest(),
         scope='Affine changes to the 464 regulated-load observations. Worst separate high and low drops. Use the highest feed current on both heat evaluations. SQP10AJB-8R2 screened at 8.10 to 8.30 ohms including measurement error. No credit for switch loss cooling a regulator. U5 allowance includes 0.25 ohm series path on the electronic breaker. Earlier 5 and 8 percent low corners receive the larger 5 percent correction.',
         first=comparison)
    new=DATA.with_name('supply-10mA.json')
    if new.exists():
        y=json.loads(new.read_text())
        assert y['initial_sha256']==result['source_hash']
        result['further']=sweep(y['rows'])
        result['extra_hash']=sha256(new.read_bytes()).hexdigest()
    (base.REV/'evidence/feeds.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
