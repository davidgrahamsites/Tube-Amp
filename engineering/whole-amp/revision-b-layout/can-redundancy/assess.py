"""Replay the selected foil in temporary storage and analyze local connection failures."""
import json,sys,math
from bank import *
import branch_rules,opens
from return_check import fingerprint


def common(b):
    edges,tracks,labels=opens.assemble(b)
    raw=[t for t in tracks if t.net=='B_RAW']
    def wire_by(x,y):
        row=[t for t in raw if {t.start,t.end}=={x,y}]
        assert len(row)==1
        return 'trace/'+opens.trace_id(row[0])
    inter=wire_by((208.5,56.5),(211.5,56.5))
    main=wire_by((166.4,31.4),(184.6,31.4))
    both={'body/R501','body/R546'}
    conditions={'C30_primary_open':{inter},'bank_feed_open':{main},
        'C30_primary_and_own_bleeder_open':{inter,'body/R546'},
        'both_top_resistors_open':both,'both_plane_witnesses_removed':{'plane/In1.Cu','plane/In6.Cu'},
        'both_top_pads_lost':{'pad/R501.1','pad/R546.1'},
        'upstream_header_lost':{'pad/J1106.3'},'one_catch_pad_lost':{'pad/D511.1'}}
    return {k:dict(cuts=sorted(f),retained=opens.assess(edges,f))for k,f in conditions.items()}


def calculate():
    receipt=verify()
    native=read(E/'native.json')
    assert native['earlier']==REFERENCE and native['exit_code']==0
    assert all(digest(HERE/k)==v for k,v in native['source_hashes'].items())
    for plane,data in native['GND_local']['local'].items():
        assert all(checks['0.4'] for checks in data['witness'].values())
        assert native['GND']==receipt['copper']['identity']['changed_hashes']['GND'][1]
    with stage()as(out,r,external):
        separate.apply(out)
        assert digest(out/PCB)==receipt['prefill_hash']
        a=load_board(out/PCB)
        apply(out)
        b=load_board(out/PCB)
        assert fingerprint(a)['B_RAW']==native['prior_raw'] and fingerprint(b)['B_RAW']==native['raw']
        assert all(t.net!='B_RAW'for t in b.vias)and not any(z.net=='B_RAW'for z in b.zones)
        assert abs(native['foil_mm']-b.stackup.layer('In3.Cu').thickness_mm)<1e-8
        both=dict(previous=opens.analyze(a),branch=opens.analyze(b))
        faults=dict(previous=common(a),branch=common(b))
        report=dict(all_lengths_mm=True,limits=branch_rules.limits(),branch=branch_rules.clearance(b),
              demand=branch_rules.demand(b),factory={n:digest(HERE/n)for n in ('branch_rules.py','opens.py','assess.py')},
              prior=REFERENCE,refilled=native['native'],connection_graph=both,example_faults=faults,
              ground_assumption='Count only checked In1 and In6 plane paths. Never credit parallel ground tracks.',
              scope='Use the final unchanged ground fingerprint for both graphs. Compare the B_RAW geometry after checking both hashes.',
              hardware_verified=False,operation_authorized=False,release=False)
    assert not out.exists()
    assert verify()==receipt
    return report


if __name__=='__main__':
    result=calculate()
    encoded=json.dumps(result,indent=2,allow_nan=False)+'\n'
    save=E/'opens.json'
    if sys.argv[1:]==['--record']:save.write_text(encoded)
    else:assert json.loads(encoded)==read(save)
    for k,row in result['connection_graph'].items():
        print(k,[(n,m['total'],len(m['lost']))for n,m in row['summary'].items()])
