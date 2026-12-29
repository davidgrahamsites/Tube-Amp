"""Derive unpowered inspection targets. This module never reads a live board."""
from collections import Counter,defaultdict
from itertools import combinations
from math import comb
from records import NAMES,TIE,topology,wires
from socket_checks import targets


def item(group,place,target,method,source):
    return dict(group=group,location=place,reference=target,check=method,source=source)


def check_parts(src,positions):
    study=src.read('one-summary.json')
    assert not study['order_quantity'] and not study['hardware_verified']
    lines=src.read('one-uses.csv')
    requested={r['mpn']:int(r['fit']) for r in src.read('one-parts.csv')}
    assert len(requested)==study['parts']==230
    demand=Counter()
    covered=set()
    for r in lines:
        assert r['approved']=='0' and int(r['count'])>0
        demand[r['mpn']]+=int(r['count'])
        key=(r['owner'],r['ref'])
        if r['owner'] in NAMES.values():
            assert key not in covered
            assert positions[key]['proposed_part']==r['mpn']
            covered.add(key)
        yield item('Fit',' '.join(key),r['mpn']+' x'+r['count']+' | '+r['use'],r['check'],'one-uses.csv')
    assert demand==requested and sum(demand.values())==673
    assert covered=={k for k,v in positions.items() if v['category']=='part'}
    for key,row in positions.items():
        if key not in covered:
            yield item('Site',' '.join(key),row['category']+' | '+row['value'],row['check'],'one-positions.csv')
    for row in src.read('one-sockets.csv'):
        yield item('Service',row['ref'],row['device']+' | '+(row['candidate_socket'] or 'Check separate mounting'),
                   row['check'],'one-sockets.csv')
    for row in src.read('one-stock.csv'):
        yield item('Owned',row['item'],row['record']+' | '+row['condition'],row['check'],'one-stock.csv')
    for row in src.read('one-retired.csv'):
        yield item('Retired',row['board']+' '+row['ref'],'Earlier reference only',
                   'Check for an unintended old connection or duplicated part. Compare function and revision.','one-retired.csv')
    for row in src.read('one-unresolved.csv'):
        yield item('Hold',row['group'],row['need'],row['action'],'one-unresolved.csv')


def groups(nets,opens):
    for (k,n),points in sorted(nets.items()):
        for point in sorted(points)[1:]:
            yield item('Trace',NAMES[k],f'Net {n} | {sorted(points)[0]} to {point}',
                'Trace both ends on the released drawing. Define a physical test for the actual assembly stage.',
                'conductor-ledger.csv')
    for b,p in sorted(opens):
        yield item('Unused',b,p,'Check for no assigned wire or external trace. Check the device pin function separately.',
                   next(k for k,v in NAMES.items() if b==v)+'-packages.json')
    for pin in ('NT630.1','NT630.3'):
        yield item('Tie','Reverb',f'{pin} to NT630.2 | {TIE[pin]} to GND',
                   'Verify the one specified junction and the separate path on its approach.','reverb-packages.json')


def harness(contacts,extra):
    entries=defaultdict(list)
    for (name,slot),r in contacts.items():
        entries[name].append((slot,r['Net']))
        yield item('Wire',f'{name}.{slot}',f"{r['Family']} | {r['Drawing contact']} | {r['Net']} | {r['Far end']}",
                   ('Keep the cavity empty. Verify the key, insulation and unused contact.' if r['Net']=='-' else
                    'Match both views and enter the wire record. Verify each conductor and the intended return.'),'wire-check.csv')
    for row in extra:
        entries['RV602'].append((int(row['slot']),row['current_net']))
        yield item('External','RV602.'+row['slot'],'External PH3 | '+row['current_net']+' | lug '+row['alpha_lug'],
                   'Check the isolated control lead against the controller and both connector views. Exclude JR4 audio.',
                   'panel-ends.csv')
    for name,rows in sorted(entries.items()):
        for (i,a),(j,b) in combinations(sorted(rows),2):
            if '-' in (a,b):
                role='Empty'
                method='Verify the blank cavity and key. Do not install a contact for a test.'
            elif a==b:
                role='Common'
                method='Identify the intended junction on the released wire drawing. Check each conductor before the join.'
            else:
                role='Separate'
                method='Check for an unintended join on the disconnected lead. Account for attached devices and intentional branches.'
            yield item(role,name,f'Slots {i} and {j} | {a} and {b}',method,
                       'panel-ends.csv' if name=='RV602' else 'wire-check.csv')


def boundaries(src,nets):
    for k,name in NAMES.items():
        local=[n for b,n in nets if b==k]
        merged=(set(local)-set(TIE.values()))|{'NT630 group'} if k=='reverb' else set(local)
        assert len(local)-len(merged)==(2 if k=='reverb' else 0)
        yield item('Separation',name,f'{len(merged)} intended groups | {comb(len(merged),2)} different pairs',
                   'Reconcile every grouped net with independent short-test coverage at the correct build stage. Map off-board devices separately.',
                   'conductor-ledger.csv')
    d=src.read('earth.json')
    assert d['nominal']['direct'] and d['nominal']['separate_bond'] and not d['hardware_verified']
    for name,part in d['protection'].items():
        yield item('Bond',name,'J7.3 protective path | '+part,'Identify each accessible piece and its protection. Record the approved bond test or documented exception.','earth.json')
    for name,part in d['isolate'].items():
        yield item('Isolation',name,'Check unintended path | '+part,'Inspect insulation before the common bond is installed. Verify the complete assembly separately.','earth.json')
    yield item('Common bond','GB1','Signal common to chassis near J1','Verify one permanent connection. Keep the JPE1 safety stud independent.','earth.json')
    rows=src.read('package-gaps.csv')
    flags=[q for q in rows if 'surface' in q['disposition'] or 'air' in q['disposition']]
    assert len(flags)==41,len(flags)
    bleeders={'R'+str(i) for i in (501,502,544,545,546,547,548,549)}
    # The two low ends also see full voltage across a failed part. Check them explicitly.
    rated=[q for q in rows if 'voltage review' in q['disposition'] or
           (q['board']=='power' and q['ref'] in bleeders)]
    assert len(rated)==12
    assert {q['ref'] for q in rated}==bleeders|{'D4','D6','D510','D511'}
    for cap,hi,lo in (('C29','R501','R502'),('C30','R546','R549')):
        for pin,end,net in (('1',hi,'B_RAW'),('2',lo,'GND')):
            assert {cap+'.'+pin,end+'.'+pin}<=set(nets['power',net])
            yield item('Termination','PowerControl '+cap+'.'+pin,'Local end '+end+'.'+pin+' | '+net,
                       'Check the direct path at the capacitor. Keep the other capacitor lead and the shared rail out of this path. A common net name cannot prove this connection.',
                       'power-packages.json')
    for q in rated:
        yield item('Voltage',q['board']+' '+q['ref'],f"Pins {q['pin_a']} and {q['pin_b']} | {q['a']} and {q['b']}",
                   ('Check full rail voltage across the failed part and both ends. Confirm the other string remains independent.'
                    if q['ref'] in bleeders else 'Establish the actual working and fault voltages for this pair. Recheck the insulation basis.'),
                   'package-gaps.csv')
    for q in flags:
        yield item('Package',q['board']+' '+q['ref'],f"Pins {q['pin_a']} and {q['pin_b']} | {q['a']} and {q['b']}",
                   'Resolve the flagged spacing. Check the real part, lands, solder, environment and approved insulation limits.','package-gaps.csv')


def plan(src):
    nets,pins,opens,positions=topology(src)
    contacts,extra=wires(src,pins)
    records=[r for series in (check_parts(src,positions),groups(nets,opens),harness(contacts,extra),boundaries(src,nets))
             for r in series]
    records.extend(item(*fields) for fields in targets(src,nets,contacts))
    return records
