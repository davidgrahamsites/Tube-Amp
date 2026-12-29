"""Read the three actual delivery resistors before SPICE. Reconcile the fixed-current voltage drops."""
from installed_regulators import *
import carrier_supply as direct
from unittest.mock import patch


def deck_values(supply,i,ma):
    case=supply.query(i,ma,True)
    raws=direct.a.DEL.bank_deck
    loads=[]
    class Captured(Exception):pass
    def record(*args,**options):
        deck,currents=raws(*args,**options)
        assert hashlib.sha256(deck.encode()).hexdigest()==case['deck']['after']
        rows=[z for z in deck.splitlines()if z.startswith('Rdelivery')]
        loads.append((rows,currents))
        raise Captured
    with patch.object(direct.a.TRIAL,'trial_manifest',lambda:supply.manifest),patch.object(direct.a.DEL,'bank_deck',record):
        try:direct.exercise(i,supply.source['rows'][i],supply.currents['rows'][i],ma*.001)
        except Captured:pass
    assert len(loads)==1
    return loads[0]


SOURCE=R.parent/'aux-supply/results/fused-bank-feed.json'
BOUNDARY=E/'boundary.json'
OUT=E/'delivery.json'


def run(root,verify):
    supply=Supply(root/'board')
    config,=[row for row in read(SOURCE)['scenarios'] if row['name']=='2 A delivery and 10 A charge']
    fuse=config['delivery_fuse_ohm_each']
    lead=config['external_ohm_per_branch']
    assert fuse==.22 and lead==.025 and config['charge_fuse_ohm_each']==.036
    proof=read(BOUNDARY)
    assert all(proof['inputs'][k]==v for k,v in supply.inputs.items())
    rows=[]
    for q in proof['cases']:
        i,ma=q['index'],q['increment_mA']
        assert i==61 and q['path']=='loaded wiring' and q['line_V']==198
        assert q['digest']==supply.query(i,ma,True)['deck']['after']
        lines,loads=deck_values(supply,i,ma)
        delivery={line.split()[0]:float(line.split()[-1]) for line in lines}
        assert [line.split()[:3]for line in lines]==[['RdeliveryP','rawp','load_p'],
            ['RdeliveryN','rawn','load_n'],['RdeliveryG','0','load_g']]
        for k,v in loads.items():limits.require(v,q['meter']['load_A'][k])
        rp,rn,rg=map(delivery.get,('RdeliveryP','RdeliveryN','RdeliveryG'))
        assert rp>fuse+lead and rn>fuse+lead and rg>lead
        ip,ineg=loads['IP'],loads['IN']
        ig=ip-ineg
        assert ig>0
        copper=rp-fuse-lead
        v=dict(fuse=ip*fuse,external=ip*lead,board=ip*copper,common=ig*rg)
        total=sum(v.values())
        limits.require(total,rp*ip+rg*ig)
        # A positive shift of load_g lowers the positive input and increases the negative magnitude.
        inv=rn*ineg-ig*rg
        watts=dict(positive=ip*ip*rp,negative=ineg*ineg*rn,common=ig*ig*rg)
        limits.require(ip*total+ineg*inv,sum(watts.values()))
        allowance=q['positive_reserve_V']/ip
        limit=fuse+allowance
        bank=q['positive_V'][0]+total
        limits.require(bank-(lead+copper+limit)*ip-rg*ig,16.)
        assert (limit>=fuse)==q['valid_input']
        rows.append(dict(index=i,extra_mA=ma,deck=q['digest'],input_V=q['positive_V'][0],bank_floor_V=bank,
           path_ohm=delivery,board_positive_ohm=copper,positive_A=ip,negative_A=ineg,common_A=ig,
           positive_drops_V=v,positive_total_V=total,negative_drop_V=inv,loss_W=watts,
           fuse_loss_W=ip*ip*fuse,fuse_change_at_floor_ohm=allowance,fuse_ceiling_at_floor_ohm=limit,
           external_change_at_floor_ohm=q['positive_reserve_V']/(ip+ig),
           upper_external_each_ohm=lead+q['positive_reserve_V']/(ip+ig)))
    assert len(rows)==8 and all(q['path_ohm']==rows[0]['path_ohm'] for q in rows)
    report=dict(lead_ohm=lead,delivery_fuse_ohm=fuse,charge_fuse_ohm=config['charge_fuse_ohm_each'],
            rows=rows,inputs={str(f.relative_to(R.parent)):sha(f)for f in
                [SOURCE,BOUNDARY,Path(__file__),Path(direct.__file__),Path(direct.a.DEL.__file__)]},
            method='Recover the actual signed load deck at row 61. Hold both load currents fixed. Include the common return once. Use both delivery fuses and both charging fuses. Quantify the electrical boundary without changing any protection choice. The historical PCB and external wiring allowances are separate from local board heat.',**HOLD)
    if verify:assert read(OUT)==report
    else:OUT.write_text(json.dumps(report,sort_keys=True,allow_nan=False,indent=1)+'\n')
    print('delivery.py',[(x['extra_mA'],round(1000*x['fuse_change_at_floor_ohm'],4))for x in rows])


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]),'--check'in sys.argv)
