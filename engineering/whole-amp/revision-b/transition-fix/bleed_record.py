"""Check the F electrical interface and compact bleed evidence. No board or control operation."""
from pathlib import Path
import sys,json
from hashlib import sha256
from math import isclose
import bleed

D=Path(__file__).resolve().parent
W=D.parents[1]
F=W/'return-carrier/revision-f'
SEAL=F/'evidence/seal.json'
PINS=F/'evidence/intent.json'
PCB=F/'board/T05_Return.kicad_pcb'
OUT=D/'bleed.json'
OFFER=D/'bleed-offer.json'
OLD=D.parent/'bridge-support/offers.json'
RANK=D.parent/'return-duration/resistors.json'


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def native():
    s,d=read(SEAL),read(PINS)
    assert not any(s[k]for k in ('hardware_verified','operation_authorized','release'))
    assert digest(PCB)==s['files'][PCB.name] and digest(PINS)==s['evidence'][PINS.name]
    assert d['U2']['value']=='TPA3128D2DAPR'
    assert d['U2']['pins']['10']=='LINP' and d['U2']['pins']['11']=='LINN'
    pins=dict(C10='EQ_OUT AC_P',C11='GND AC_N',R18='AC_P LINP',R19='AC_N LINN',
             J4='BENCH_15V SD_CMD',J5='MUTE_CMD GND',J7='BENCH_15V R1_TOP')
    for name,p in pins.items():assert list(d[name]['pins'].values())==p.split()
    for n in ['R18','R19']:
        assert d[n]['value']=='499' and d[n]['fields']['Trial part']=='ERA-8AEB4990V'
    return pins


def sourcing():
    u=read(OFFER)
    assert u['record']['productCode']=='C92068' and u['model']=='BAT54ALT1G'
    assert u['page']=='https://item.szlcsc.com/93258.html' and u['record']['theRatio']==20
    assert len(u['sha'])==64 and u['checked'].startswith('2026-12-26')
    base={q['product']['productCode']:q['page_price_CNY']for p in [OLD,RANK]for q in read(p)['offers']}
    base.update({q['record']['productCode']:q['display_CNY']for q in read(D/'offers.json')['rows']})
    position_CNY=u['display_CNY']+sum(base[k]for k in ('C469656','C110776','C178702'))
    return dict(guard_CNY=position_CNY,paired_CNY=4*base['C2692823']+2*base['C122538'],
                 checkout=False,payment=False,order=False)


def results():
    parts=sourcing()
    paths=[SEAL,PINS,PCB,OLD,RANK,OFFER,Path(__file__),D/'bleed.py',D/'offers.json',D/'passive.json',D/'evidence.json']
    nums=bleed.evaluate()
    reference=read(D/'passive.json')['trial']['light'][2]['trim_after_ohm']
    assert abs(reference-9301.509)<.001
    stop=read(D/'evidence.json')['current']['no_R1_unassigned_uA']
    rest=stop-nums['alternate']['max_feed_uA']-1e6*bleed.VHI/(bleed.TOP*.99)
    return dict(scope='F wiring. Unfitted passive alternatives only.',operation_authorized=False,
         hardware_verified=False,release=False,order=False,native=native(),
         inputs={str(p.relative_to(W)):digest(p)for p in paths},parts=parts,
         combined_remaining_uA=rest,calc=nums)


def close(a,b):
    if isinstance(a,float):return isclose(a,b,rel_tol=1.e-8,abs_tol=1.e-10)
    if isinstance(a,list):return len(a)==len(b) and all(close(m,n)for m,n in zip(a,b))
    if isinstance(a,dict):return a.keys()==b.keys() and all(close(z,b[k])for k,z in a.items())
    return a==b


if __name__=='__main__':
    if sys.argv[1:]==['--sample']:
        from market import fetch
        if OFFER.exists():raise SystemExit('Original snapshot already exists')
        OFFER.write_text(json.dumps(fetch('93258','BAT54ALT1G'),indent=1,ensure_ascii=False)+'\n')
    elif sys.argv[1:] and sys.argv[1:]!=['--save']:raise SystemExit('Use --save for a new local receipt')
    q=results()
    if sys.argv[1:]==['--save']:OUT.write_text(json.dumps(q,indent=1,allow_nan=False)+'\n')
    assert close(q,read(OUT))
    print('bleed_record.py checked',len(q['inputs']),'inputs',q['parts'],'remaining',q['combined_remaining_uA'])
