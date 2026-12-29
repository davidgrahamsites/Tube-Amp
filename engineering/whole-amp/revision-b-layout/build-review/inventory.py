"""Produce the working fitted-set parts and contact schedules, with a separate R605 population rule."""
from reconcile import *
from decimal import Decimal
from math import ceil

PANEL={f'J101{i}' for i in (1,2,3,4,5,6,7,9)}
PAIR={'R21','R22','R145','R146'}
OWNER={'main':'Main','power':'PowerControl','reverb':'Reverb'}
def fittings(geo):
    base={(r['board'],r['ref']):r for r in table(L/'evidence/b1-positions.csv')}
    wires=read(L/'evidence/b1-plugs.json')
    assert all(digest(L/'evidence'/n)==h for n,h in wires['results'].items())
    plugs={(p['board'],p['ref']):p for p in wires['plugs']}
    assert set(plugs)=={k for k,r in base.items()if r['kind']=='interface'}
    u=read(L/'board-fit/upright-inputs.json')
    header=u['header']['part']
    assert header=='430450414' and u['terminal']['part']=='430300008'
    out=[];pins=[];items=[]
    def count(owner,ref,mpn,pcs,scope):
        assert mpn and int(pcs)>0
        items.append(dict(group=owner,ref=ref,mpn=mpn,pcs=int(pcs),scope=scope))
    for b in BOARDS:
        for ref,p in sorted(geo[b]['parts'].items()):
            old=base.get((b,ref),{})
            mpn=old.get('mpn','')
            kind=old.get('kind','part')
            rule={'part':'Check body, lead form and rating','interface':'Match numbered pins and latch','mount':'Hardware open','net tie':'Copper junction'}[kind]
            if b=='main' and ref in PAIR:
                assert p['value']=='200k'
                mpn='FMP200JR-52-200K'
                rule='Two parallel 200 kΩ per branch. Do not fit 100 kΩ.'
            if b=='power' and ref in {'R550','R551','R552'}:
                mpn='MF0207FTE52-1M'
                rule='Check the complete three-resistor chain, spacing and discharge.'
            if b=='main' and ref in PANEL:
                assert mpn=='430450402' and '43045-0412' in p['footprint']
                mpn=header
                rule='Use the vertical trial. Check 0414 against the 0412 family footprint and inspect both peg holes.'
            if b=='reverb' and ref=='R605':
                assert mpn=='CPF3220R00FKEE6' and p['value']=='220'
                kind='external'
                rule='Leave the board body site empty. One separate 220 Ω resistor only. Support and termination open.'
            if b=='power'and ref=='Q202':rule='Verify full 2N7002P,215 suffix against the shorter schematic label.'
            if kind=='interface':
                plug=plugs[b,ref]
                assert len(plug['positions'])==len(p['pins'])
                count('Mate',ref,plug['mate'],1,b)
                if plug['contacts']:count('Contact',ref,plug['terminal'],plug['contacts'],b)
                for pin in plug['positions']:
                    raw=p['pins'][str(pin['number'])]
                    net='' if raw.startswith('unconnected-') else raw
                    assert net==pin['net'],(b,ref,raw,pin)
                    pins.append(dict(board=b,header=ref,mpn=mpn,mate=plug['mate'],terminal=plug['terminal']or 'Screw',
                        pin=pin['number'],net=net or 'EMPTY',far_end=pin['far'],other_possible_headers=' '.join(plug['same_family_peers'])))
            if mpn:count(OWNER[b],ref,mpn,1,kind)
            assert mpn or kind in ('net tie','mount')
            out.append(dict(board=b,ref=ref,kind=kind,value=p['value'],mpn=mpn,package=p['footprint'],
                prior_mpn=old.get('mpn',''),prior_value=old.get('value',''),prior_package=old.get('package',''),
                review=rule,release=0))
    assert len(out)==449 and len(pins)==182 and sum(x['net']=='EMPTY'for x in pins)==20
    assert sum(r['pcs'] for r in items if r['group']=='Contact')==78
    # Carry only the separate demands. Replace all three older boards and their connector lists.
    for r in table(OLD/'one-uses.csv'):
        owner=r['owner']
        if owner in ('Headers','Mates','Contacts','Return'):continue
        if owner in OWNER.values() and r['ref'] not in {'J3','J4','R151','C151','R234'}:continue
        count(owner,r['ref'],r['mpn'],r['count'],'Separate study')
    return out,pins,items

def costing(items):
    old={q['mpn']:q for q in table(OLD/'one-parts.csv')}
    b1={q['mpn']:q for q in table(L/'evidence/b1-china.csv')}
    fresh={q['model']:q for q in read(E/'catalog.json')}
    demand=Counter()
    for row in items:demand[row['mpn']]+=row['pcs']
    assert demand['CPF3220R00FKEE6']==1 and demand['430450414']==8 and not demand['430450402']
    assert demand['FMP200JR-52-200K']==4
    amounts=[]; total=Decimal(0)
    for part,n in sorted(demand.items()):
        v=old.get(part,{})
        source=b1.get(part,{})
        url=source.get('mainland')or v.get('url','')
        code=source.get('code')or v.get('code','')
        observed=stock=display=price=qty=cost=''
        if part in fresh:
            r=fresh[part]
            assert r['record']['productModel']==part
            code,url,observed,stock,display=r['record']['productCode'],r['page'],r['checked'][:10],r['total'],r['display_CNY']
        if v.get('unit_cny') and v['minimum'] and v['step'] and code==v['code'] and v['price_date']:
            step=int(v['step'])
            minimum=int(v['minimum'])
            qty=minimum+max(0,ceil((n-minimum)/step))*step
            if qty==int(v['retail_pcs']) and int(v['stock']or 0)>=qty and v['url']==url:
                price=v['unit_cny']
                cost=Decimal(price)*qty
                assert abs(cost-Decimal(v['estimate_cny']))<=Decimal('.0001')
                total+=cost
            else:qty=''
        amounts.append(dict(mpn=part,study_pcs=n,code=code,lead=url,checked=observed,stock_snapshot=stock,
            display_cny=display,earlier_pack_pcs=qty,earlier_unit_cny=price,price_date=v['price_date']if price else '',
            partial_cny=str(cost),prior_source=v.get('price_source','')if price else '',payment_verified=0,delivery_verified=0,release=0))
    for r in amounts:
        seen=r['stock_snapshot']
        sufficient=seen!='' and int(seen)>=int(r['study_pcs'])
        r['stock_check']='No current item record'if seen==''else ('Enough for positions' if sufficient else 'Short')
        r['matched_pack_estimate_cny']=r['partial_cny'] if r['partial_cny'] and sufficient and int(seen)>=int(r['earlier_pack_pcs']) else ''
    return amounts,total

def output(geo,check):
    rows,pins,items=fittings(geo)
    amounts,total=costing(items)
    fields=['board','ref','kind','value','mpn','package','review']
    blank=[{**{f:r[f]for f in fields},**dict(as_built='',observed='',evidence='',date='',reviewer='',result='')}for r in rows]
    if (E/'inspection.csv').exists() and not check:
        assert table(E/'inspection.csv')==blank,'Preserve the edited inspection sheet.'
    for name,data in [('positions',rows),('contacts',pins),('uses',items),('cost',amounts),('inspection',blank)]:
        put(name+'.csv',data,check)
    info=dict(positions=len(rows),pin_slots=len(pins),open_slots=20,ordered=False,release=False,uses=len(items),
        part_numbers=len(amounts),source_links=sum(bool(q['lead'])for q in amounts),eligible_lines=sum(bool(x['partial_cny'])for x in amounts),
        historical_partial_cny=str(total),added_refs=[x['ref']for x in rows if not x['prior_package']],
        changed_footprints=sum(bool(x['prior_package'])and x['prior_package']!=x['package']for x in rows),
        changed_values=sum(bool(x['prior_value'])and x['prior_value']!=x['value']for x in rows))
    info.update(stock_checked=sum(bool(r['checked'])for r in amounts),
        short=sum(r['stock_check']=='Short' for r in amounts),
        matched_pack_lines=sum(bool(r['matched_pack_estimate_cny'])for r in amounts),
        matched_pack_subtotal_cny=str(sum(Decimal(r['matched_pack_estimate_cny'] or '0')for r in amounts)))
    put('stock-gaps.csv',[q for q in amounts if q['stock_check']!='Enough for positions'],check)
    write('inventory.json',info,check)
    print(info)
if __name__=='__main__':output(read(Path(sys.argv[1])),sys.argv[2]=='--check')
