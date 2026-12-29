"""Pin mainland item codes and verify the measured-pair candidates."""
from pathlib import Path
import json,sys
from hashlib import sha256
import re
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
OUT=E/'capacitors.json'
INTENT=HERE.parent/'revision-c/evidence/intent.json'
# Keep listing identity separate from current stock or a purchase.
BASE={
  'C4':('49558243','C47345134','0805CG102F500NT',1000.),
  'C5':('115062','C113826','CC0805JRNPO9BN181',180.),
  'C6':('177117','C165734','0603CG180F500NT',18.),
  'C7':('108337','C107121','CC0805JRNPO9BN681',680.),
  'C8':('2180','C1828','0805CG560J500NT',56.),
  'C9':('53406446','C50767271','TCC0603COG470F500CT',47.)
}
# This is a set of values to sort. It is not a replacement BOM.
EXTRA={
 '2012':('C1660','0603CG3R3C500NT',3.3),'2026':('C1674','0603CG5R6C500NT',5.6),
 '54440':('C53424','0603CG7R5C500NT',7.5),'408002':('C415407','GRM1885C1H7R5CA01D',7.5),
 '6236327':('C5375817','TCC0603COG240G500CT',24.),'93863':('C92670','0603CG270J500NT',27.),
 '514606':('C501847','0603CG300F500NT',30.),'2022':('C1670','0603CG430J500NT',43.),
 '2024':('C1672','0603CG500J500NT',50.),'2027':('C1675','0603CG510J500NT',51.),
 '3004532':('C2836770','0603CG220G500NT',22.),'21748404':('C20416462','TCC0603COG8R2B500CT',8.2),
 '181517':('C170132','CL10C220JB81PNC',22.),'349134':('C376775','TCC0603COG220J500CT',22.),
 '352046':('C379840','0603CG7R5C101NT',7.5),'18339472':('C17210404','GCM1885C1H430FA16D',43.),
 '4420530':('C3852042','HH18N270F500CT',27.),'24025722':('C22402112','C0603C430J5GACTU',43.),
 '336031':('C361200','C1608C0G1H270JT000N',27.),'6236328':('C5375818','TCC0603COG7R0B500CT',7.),
 '778850':('C730451','CL10C7R5BB8NNNC',7.5),'137831':('C126551','GCM1885C1H180FA16D',18.)
}


def sha(f):
    return sha256(f.read_bytes()).hexdigest()


def products(rows):
    intent=json.loads(INTENT.read_bytes())
    expected={k[0]:(ref,*k[1:]) for ref,k in BASE.items()}
    expected.update({key:('C9' if key!='137831' else 'C6',*v) for key,v in EXTRA.items()})
    assert set(expected)==set(rows)
    catalog=[]
    for key,(ref,code,mpn,value) in expected.items():
        row=rows[key]
        part=row['product']
        assert row['url']==f'https://item.szlcsc.com/{key}.html' and len(row['sha256'])==64
        assert part['productCode']==code and part['productModel']==mpn
        if key not in EXTRA:
            assert intent[ref]['fields']['Trial part']==mpn and intent[ref]['fields']['China code']==code
        size=part['encapsulationModel']
        assert size in intent[ref]['footprint'] and size in ('0603','0805')
        label=part['productName']
        voltage=int(re.search(r'(\d+)V',label)[1])
        assert voltage>=50
        # On small values the seller can put the tolerance before the nominal value.
        cap,unit=re.search(r'(?<![±\d.])(\d+(?:\.\d+)?)([pn]F)',label).groups()
        assert abs(float(cap)*(1000 if unit=='nF' else 1)-value)<1e-8,label
        amount,unit=re.search(r'±(\d+(?:\.\d+)?)(pF|%)',label).groups()
        tol=float(amount)*(value/100 if unit=='%' else 1.)
        assert part['minBuyNumber']>=1 and part['theRatio']>=1
        assert row['total']>=0 and row['page_price_CNY'] is not None
        catalog.append(dict(id=key,ref=ref,code=code,part=mpn,nominal_pF=value,tolerance_pF=tol,
                    volts=voltage,listed=row['total']>0,step=part['theRatio'],sample_CNY=row['page_price_CNY']))
    assert len({x['code'] for x in catalog})==len(rows)
    return catalog


def run(work,check):
    if check:
        rows=json.loads(OUT.read_bytes())['receipts']
    else:
        rows={f.stem:json.loads(f.read_bytes()) for f in (work/'parts-timing').glob('*.json') if f.stem in
               set(EXTRA)|{s[0] for s in BASE.values()}}
    catalog=products(rows)
    record=dict(receipts=rows,records=catalog,sources={f.name:sha(f)for f in (Path(__file__),INTENT)},
            supplier='LCSC China',quote=False,payment_confirmed=False,delivery_confirmed=False,
            order=False,hardware_verified=False,release=False)
    if not check:OUT.write_text(json.dumps(record,indent=1,ensure_ascii=False,allow_nan=False)+'\n')
    assert json.loads(OUT.read_bytes())==record
    print('capacitors.py verified',len(rows),'items',sum(x['listed']for x in catalog),'show stock')


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]),'--check' in sys.argv)
