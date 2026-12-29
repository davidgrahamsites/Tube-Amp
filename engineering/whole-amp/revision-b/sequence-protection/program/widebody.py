"""Check compact-count, high-voltage wirewound alternatives using the same setpoint."""
from stack import sweep,parts,PACKAGES
from rails import CEILING,T,TMAX

# Separate Chinese maker inquiries. No stock, temperature or inductance assumed.
MAKER='https://doublecircle.com/upload/2025-03/174306125857639300.pdf'
LOWER_ARMS={
    'single_3':(((48890,1),),'RX70-3W'),
    'pair_2':(((24445,1),)*2,'RX70-2W'),
    'pair_3':(((24445,1),)*2,'RX70-3W'),
    'three_2':(((16300,1),(16300,1),(16290,1)),'RX70-2W'),
    'three_3':(((16300,1),(16300,1),(16290,1)),'RX70-3W'),
}
UPPER_ARMS={
    'single':((232,1),),
    'two_series':((116,2),),
    'two_parallel':((464,1),)*2,
    'three_parallel':((696,1),)*3,
}

def build(upper,which):
    lower,package=LOWER_ARMS[which]
    pkgs={(arm,r):'RX70-0.5W'if arm=='U'else package for arm,r in parts(upper,lower).values()}
    return sweep(upper,lower,pkgs)

def exact(which,shorted):
    # Maximize the loaded chip power after isolation with a 300 V rail.
    # Set all other series resistances low. P scales as r / (r + other)^2.
    # The maximum is at r = other, clipped to the chip tolerance.
    stages,pkg=LOWER_ARMS[which]
    group=[(i,r,pkg)for i,(r,n)in enumerate(stages)if i!=shorted]+[(-1,232,'RX70-0.5W')]
    rows=[]
    for index,r,part in group:
        other=sum(v*(1-T)for j,v,w in group if j!=index)
        point=min(r*(1+T),max(r*(1-T),other))
        w=CEILING**2*point/(point+other)**2
        p,v,end,*_=PACKAGES[part]
        cap=p*(end-TMAX)/(end-70)
        max_t=end-w*(end-70)/p if w<=p else None
        rows.append(dict(ohm=r,package=part,target_ohm=point,others_ohm=other,peak_W=w,
            allowed_W=cap,proportion=w/cap,ceiling_C=max_t,voltage_V=CEILING*point/(point+other),
            shorted_index=shorted,hot_screen=w<=cap))
    return max(rows,key=lambda y:y['proportion'])

def run():
    cases={key:build(UPPER_ARMS['single'],key)for key in LOWER_ARMS}
    for key,q in cases.items():
        assert q['bodies']==1+len(LOWER_ARMS[key][0])
        assert not q['faults']['open-U-232']['result']['path']
        assert all(not row['result']['path']for k,row in q['faults'].items()if k.startswith('open-L'))
        q['exact_intact_charge']=exact(key,None)
        q['exact_single_short']=max((exact(key,i)for i in range(q['bodies']-1)),key=lambda x:x['proportion'])
        assert not q['exact_single_short']['hot_screen']
        assert q['exact_single_short']['peak_W']<=q['highest_fault']['power_bound_W']
        assert q['exact_intact_charge']['peak_W']<=q['highest_intact']['power_bound_W']
        assert q['highest_intact']['voltage_within_absolute']
    assert cases['single_3']['healthy']['requested']['L48890x1']['nominal_already_over_hot']
    assert cases['pair_2']['highest_intact']['nominal_already_over_hot']
    assert all(cases[k]['highest_intact']['within_hot_rating']for k in ('pair_3','three_2','three_3'))
    # Alternatives above ADJ. Identical lower chain, so only upper faults need comparison.
    controls={}
    for key,path in UPPER_ARMS.items():
        q=build(path,'three_2')
        controls[key]=dict(bodies=q['bodies'],max_body_box_sum_mm2=q['max_body_box_sum_mm2'],
            faults={k:r['result']for k,r in q['faults'].items()if '-U-'in k})
    return dict(maker=MAKER,grade='W C6',initial_fraction=.0005,tcr_ppm=10,
       maker_minimum_pieces=10,exact_stock=False,quote=False,ordered=False,
       lower_choices=cases,upper_choices=controls)
