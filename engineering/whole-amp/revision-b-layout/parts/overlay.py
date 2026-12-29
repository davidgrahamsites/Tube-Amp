"""Give every board position and mating part a review identity. No order quantities."""
import csv
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'capture'))
from paths import read,dump,sha,E,R
from plugs import terminate,crossover

sys.path.insert(0,str(R/'kit'))
from china_routes import route

ORIGIN=R/'evidence'
MAP=ORIGIN/'wire-map.json'
TAGS={'main':'Main','power':'PowerControl','reverb':'Reverb'}
CHANGE={'D440':'BAV21','D441':'BAV21','D442':'BAV21','D510':'UF4007-E3/54','D511':'UF4007-E3/54'}
REVIEW={'C15','C22','C150','C27','C28','C440','RV10','U4','U6','J1109','U210','U3','J1018'}


def table(name):
    with (ORIGIN/name).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def index():
    previous={(r['board'],r['ref']):r for r in table('one-positions.csv')}
    plugs=[]
    installed=[]
    totals=Counter()
    wire=read(MAP)
    for t,owner in TAGS.items():
        s=read(E/(t+'-source.json'))
        for ref,part in sorted(s['positions'].items()):
            old=previous.get((owner,ref))
            category=old['category'] if old else 'interface'
            prefix=old['proposed_part'] if old else ''
            mpn=prefix
            verify='Check the package, rating and actual size.'
            if category=='interface':
                j=terminate(ref,part,s['headers'].get(ref),wire)
                j['board']=t
                plugs.append(j)
                mpn=j['header']
                verify='Check the matching pair, keying, pin order and strain relief.'
            elif category=='part':
                assert mpn,(t,ref)
                if t=='power' and ref in CHANGE:
                    mpn=CHANGE[ref]
                    verify='Replacement study. Check leakage, forward drop, polarity and fault current.'
            elif category in ('net tie','mount'):
                assert not mpn
                verify='Copper only.' if category=='net tie' else 'Mounting hole. Hardware open.'
            else:raise ValueError((t,ref,category))
            if ref in REVIEW:verify+=' Check the B1 land and lead drawing.'
            if mpn:totals[mpn]+=1
            installed.append(dict(board=t,ref=ref,kind=category,value=part['value'],mpn=mpn,
                  earlier_mpn=prefix,package=part['footprint'],review=verify,approved=0))
    assert len(installed)==444
    mates=Counter(j['mate'] for j in plugs)
    contacts=Counter()
    for j in plugs:
        if j['contacts']:contacts[j['terminal']]+=j['contacts']
    return installed,crossover(plugs,wire),totals,mates,contacts


def identify(mpn,prior,local):
    if mpn in local:
        return local[mpn]
    old=prior.get(mpn,{})
    link=old.get('china_catalog','')
    if link and not route(link):raise ValueError((mpn,link))
    return dict(maker=old.get('maker',''),code=old.get('code',''),mainland=link,
                evidence='Revision B identity' if old else 'Verify the manufacturer number')


def rows(onboard,mates,contacts):
    prior={x['mpn']:x for x in table('one-parts.csv')}
    local=read(Path(__file__).with_name('candidates.json'))
    for mpn,n in sorted((onboard+mates+contacts).items()):
        spec=identify(mpn,prior,local)
        if spec['mainland']:assert route(spec['mainland']),mpn
        yield dict(mpn=mpn,board_pcs=onboard[mpn],mate_pcs=mates[mpn],crimps=contacts[mpn],total=n,
            maker=spec['maker'],code=spec['code'],mainland=spec['mainland'],
            search='https://so.szlcsc.com/global.html?k='+quote(mpn,safe=''),
            evidence=spec['evidence'],approved=0)


def emit(name,values):
    with (E/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(values[0]))
        w.writeheader()
        w.writerows(values)


def main():
    parts,h,a,b,c=index()
    items=list(rows(a,b,c))
    assert sum(q['total'] for q in items)==sum(a.values())+sum(b.values())+sum(c.values())
    emit('b1-positions.csv',parts)
    emit('b1-china.csv',items)
    h.update(positions=len(parts),onboard=sum(a.values()),mates=sum(b.values()),crimps=sum(c.values()),
        families=dict(Counter(j['family'] for j in h['plugs'])),identities=len(items),
        mainland_identity_links=sum(bool(q['mainland']) for q in items),
        loaded_contacts=sum(bool(p['net']) for j in h['plugs'] for p in j['positions']),
        empty=sum(not p['net'] for j in h['plugs'] for p in j['positions']),
        sources={p.name:sha(p) for p in [MAP,ORIGIN/'one-parts.csv',ORIGIN/'one-positions.csv',
            Path(__file__).with_name('candidates.json')]+[E/(t+'-source.json') for t in TAGS]},
        results={p.name:sha(p) for p in [E/'b1-positions.csv',E/'b1-china.csv']},
        approved=0,ordered=0,hardware_verified=False,release=False)
    dump(E/'b1-plugs.json',h)
    print({k:v for k,v in h.items() if type(v)==int},h['families'],flush=True)


if __name__=='__main__':main()
