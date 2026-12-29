"""Check the candidate rails against their own devices and the stricter thermal assumptions."""
from hashlib import sha256
from pathlib import Path
import math
import json

R=Path(__file__).resolve().parents[1]
E=R/'evidence'
READ=('jack-budget','aux-currents','power-packages','bank-screen','supply-10mA','pickup-budget-120')
JC={'U4':3.,'U5':5.,'U6':3.,'U7':5.}
CONTACT={'U4':.75,'U5':1.,'U6':1.,'U7':.75}
MINIMUM={'U4':11.4,'U5':4.75,'U6':14.5,'U7':14.25}
SINKS={'earlier':(1.65,2.9,.50),'target':(1.,2.,.50),'coupled':(1.,2.,.80),'restricted':(2.,3.5,.50)}
LIMIT=97.
AIR=70.


def require(x,y):
    assert math.isclose(x,y,abs_tol=1.e-9,rel_tol=1.e-9),(x,y)


def temperature(watts,case,contact=CONTACT):
    a,b,m=SINKS[case]
    solo=watts['U4']
    share=watts['U5']+watts['U6']+watts['U7']
    first=AIR+a*solo+m*share
    second=AIR+b*share+m*solo
    return {k:(first if k=='U4' else second)+watts[k]*(JC[k]+contact[k]) for k in JC}


def set_rail(r,load):
    # Installed limits include initial error, meter error and drift.
    lo=.392+.000049*r*.995
    hi=.408+.000051*r*1.005
    return dict(set_ohm=r,nominal_V=.4+.000050*r,low_V=lo,high_V=hi,
                preload_ohm=load,low_A=lo/(load*1.01),high_A=hi/(load*.99),
                high_with_set_A=hi/(load*.99)+.000051)


def parts_check(parts):
    p={x['ref']:x for x in parts}
    assert p['U7']['mpn']=='LM7915CT/NOPB' and p['U7']['pins']=={'1':'GND','2':'NEG_RAW','3':'-15V'}
    assert p['U5']['mpn']=='L7805CV' and p['U4']['mpn']==p['U6']['mpn']=='LT3086IT7#PBF'
    values={k:p[k]['value'] for k in ('R240','R241','R245','R246','R247','R215','C212','C214')}
    assert values==dict(R240='232k',R241='10k',R245='287k',R246='13.3k',R247='4.99k',R215='820',C212='47u',C214='22u')
    for k,tap in [('C212','NEG_RAW'),('C214','-15V')]:
        assert p[k]['pins']=={'1':'GND','2':tap}
    assert p['R245']['pins']=={'1':'+15V','2':'U6_JOIN'} and p['R247']['pins']=={'1':'U6_SET','2':'U6_JOIN'}
    assert p['R246']['pins']=={'1':'+15V','2':'GND'}
    assert [p['R'+str(i)]['value'] for i in range(801,805)]==['3','3','8.2','8.2']
    return dict(U4=set_rail(232000,10000),U6=set_rail(287000+4990,13300))


def row_check(x,z,y,rails,selection):
    assert x['digest']==z['digest']==y['digest'] and x['index']==y['index']
    assert not x['old'] and all(x['checks'].values())
    require(x['added_A'],.010)
    require(x['raw_A'],x['prior_raw_A']+.022)
    require(x['raw_A'],x['prior_raw_A']+x['pickup_raw_A']+x['jack_raw_A'])
    assert x['esr'] in (.012,.12)
    i=y['out_A']
    g=y['ground_A']
    p=x['pos_V']
    n=x['neg_magnitude_V']
    r4=selection['installed_U4_ohm']
    r5=selection['installed_U5_ohm']
    i4=i['U4']+g['U4']
    i5=i['U5']+g['U5']
    require(i4,z['max_feed_A'])
    require(i5,z['logic_A'])
    require(z['U5_V'],11.4-i5*(r5[1]+.25))
    assert z['U4_V']<=p[0]-i4*r4[1]+1.e-9
    peaks={'U4':p[1]-i4*r4[0],'U5':12.6-i5*r5[0],'U6':p[1],'U7':n[1]}
    prior={k:max(w[k] for w in x['watts'])+z.get('extra_'+k+'_W',0.) for k in JC}
    top={k:peaks[k]*(i[k]+g[k])-MINIMUM[k]*i[k] for k in JC}
    w={k:max(top[k],prior[k]) for k in JC}
    tests={scenario:temperature(w,scenario) for scenario in SINKS}
    for case in SINKS:
        for k,t in temperature(prior,case).items():
            require(t,z['heat'][case][k])
    gaps={'U4':z['U4_V']-rails['U4']['high_V']-.55,'U5':z['U5_V']-8.,
          'U6':p[0]-rails['U6']['high_V']-.55,'U7':n[0]-17.5}
    assert i['U4']<.50 and i['U6']<.50 and min(gaps.values())>=0
    assert .005<=i['U5']<=1 and 7<=z['U5_V']<=peaks['U5']<=18
    assert .005<=i['U7']<=1 and 17.5<=n[0]<=n[1]<=30 and w['U7']<=15
    assert min(p)>=16 and max(p)<=27 and z['U4_V']>=13
    return dict(index=x['index'],line_V=x['line_V'],mode=y['mode'],digest=x['digest'],U4_V=z['U4_V'],
                U5_V=z['U5_V'],upper_V=peaks,headroom_V=gaps,positive_V=p,negative_magnitude_V=n,
                peak_W=top,earlier_W=prior,upper_W=w,temperatures_C=tests)


def effects(rows):
    assert len(rows)==464 and sorted(r['index'] for r in rows)==list(range(464))
    def worst(d,k):
        return max(rows,key=lambda x:x[d][k])['index']
    cooling={}
    for scenario in SINKS:
        hot=[max(r['temperatures_C'][scenario].values()) for r in rows]
        by={k:max(r['temperatures_C'][scenario][k] for r in rows) for k in JC}
        cooling[scenario]=dict(sink_and_transfer_K_W=SINKS[scenario],maximum_C=by,
           allowed_air_C=AIR+LIMIT-max(hot),above=sum(t>LIMIT for t in hot),worst_index=hot.index(max(hot)))
    weak=[r for r in rows if r['negative_magnitude_V'][0]<18.5]
    return dict(cases=len(rows),decks=len({r['digest'] for r in rows}),
        old_misses=len(weak),old_missed_decks=len({r['digest'] for r in weak}),
        old_lines=sorted({r['line_V'] for r in weak}),limits_C=cooling,
        peaks_W={k:rows[worst('upper_W',k)]['upper_W'][k] for k in JC},
        margins_V={k:min(r['headroom_V'][k] for r in rows) for k in JC},
        temperature_limit_C=LIMIT,air_C=AIR,case_K_W=JC,contact_K_W=CONTACT)


def corners(rows):
    lost=[r for r in rows if r['pos_V'][0]<16]
    return dict(count=len(rows),distinct=len({r['digest'] for r in rows}),
        minimum_positive_V=min(r['pos_V'][0] for r in rows),maximum_positive_V=max(r['pos_V'][1] for r in rows),
        minimum_negative_magnitude_V=min(r['neg_magnitude_V'][0] for r in rows),
        maximum_negative_magnitude_V=max(r['neg_magnitude_V'][1] for r in rows),
        misses=len(lost),missed_decks=len({r['digest'] for r in lost}),peak_winding_rms_A=max(r['rms_A'] for r in rows))


def run():
    src=[E/(f+'.json') for f in READ]
    hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in src+[Path(__file__)]}
    jack,receipt,parts,bank,original,pickup=[json.loads(p.read_text()) for p in src]
    assert hashes['jack-budget.json']==receipt['hashes']['jack-budget.json']
    rails=parts_check(parts['parts'])
    for k,s in rails.items():
        assert s['low_A']>=.001 and s['low_V']>=MINIMUM[k]
    assert rails['U4']['high_with_set_A']<=.0013
    # Reallocate 100 uA at full load from the 10.5 mA ground allowance.
    # The same input current with less going to ground can only reduce heat at fixed voltage.
    assert rails['U6']['high_with_set_A']<=.00127 and .0105-.0001>.009
    assert receipt['profiles']['expansion_stress']['ground_A']['U6']==.0105
    j=jack['selection']
    rows=[row_check(x,z,y,rails,j) for x,z,y in zip(jack['rows'],jack['regulated'],receipt['rows'],strict=True)]
    totals=effects(rows)
    stages=[corners(q) for q in [original['rows'],[r['row'] for r in bank['cases']],pickup['rows'],jack['rows']]]
    assert stages[0]['misses']==2 and stages[0]['missed_decks']==1
    assert totals['old_misses']==48 and totals['old_lines']==[198]
    assert all(x['count']==464 and x['distinct']==336 for x in stages)
    assert [v['above'] for v in totals['limits_C'].values()]==[24,0,0,48]
    summary=dict(rails=rails,stages=stages,totals=totals,rows=rows,hardware_verified=False,release=False,
        hashes=hashes,profiles=receipt['profiles'],parts_ordered=0,
        method='Retain each prior mean-loss upper bound. Compare it to the local peak power using the smallest series resistance. Take the larger value for each device independently. Apply 70 C air. Check the 17.5 V TI input and both installed LT3086 settings. Idle and expansion loads are bounding scenarios. No turn-on, fault or thermal transient.')
    (E/'aux-limits.json').write_text(json.dumps(summary,indent=1,allow_nan=False)+'\n')
    print(rails,totals)


if __name__=='__main__':run()
