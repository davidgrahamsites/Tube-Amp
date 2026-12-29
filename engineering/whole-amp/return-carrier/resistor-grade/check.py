"""Seal the source identities and derived numbers. Default use is offline."""
from pathlib import Path
import sys
import json
import mount
import grades_local as g
import mainland
from mount import read,sha,D,C,R

OLD={'C2692823':'PTFR0603B43K2N9','C394543':'PTFR0603B5K10N9',
     'C861486':'RT0603BRD075K49L','C394535':'PTFR0603B10K0N9',
     'C4300424':'RN73H1JTTD5491B10','C1720869':'RG1608N-4322-W-T1',
     'C2076086':'RG1608N-512-W-T1','C53280143':'PTFR0603Q5K10N9',
     'C53280145':'PTFR0603B5K10V9'}
NEW={code:model for model,code,_,_ in mainland.NEW.values()}
BOTH={**OLD,**NEW}
SUPPLY=[R/'return-duration/resistors.json',D/'offers.json']


def seller():
    out={}
    for file in SUPPLY:
        for row in read(file)['offers']:
            x=row['product']
            c=x['productCode']
            if c not in BOTH:continue
            assert c not in out and x['productModel']==BOTH[c]
            assert x['encapsulationModel']=='0603' and x['minBuyNumber']==1
            assert x['theRatio']==x['convesionRatio']
            assert row['url'].startswith('https://item.szlcsc.com/')
            assert row['total']==row['Guangdong']+row['Jiangsu']
            if c in NEW:
                id_=row['url'].split('/')[-1].split('.')[0]
                assert mainland.NEW[id_][:2]==(x['productModel'],c)
            if c in g.GRADE and c!='C861486':
                model=BOTH[c]
                value,tol,ppm=g.GRADE[c]
                assert model.startswith('PTFR0603')and model.endswith('9')
                assert tol=={'B':.1,'A':.05,'Q':.02}[model[8]]
                assert ppm=={'N':10.,'V':5.}[model[-2]]
                assert value==float(model[9:13].replace('K','.'))*1000
                assert (value<5100. or (tol>=.05 and ppm>=10.))
                key=('EBECA0901342DCBDB0ABFC8C8F9AFCF5'if c=='C19702371'else
                     'FF0B2EF5B31106388F28E532ECCD4B84')
                assert row['maker_sheet'].endswith(key+'.pdf')
            out[c]=dict(part=BOTH[c],displayed_CNY=row['page_price_CNY'],step=x['theRatio'],
                 sales_units=x['minBuyNumber'],Guangdong=row['Guangdong'],Jiangsu=row['Jiangsu'],
                 total=row['total'],source=row['url'],maker=row['maker_sheet'],as_of=row['as_of_utc'])
    assert out.keys()==BOTH.keys()
    return out


def build():
    geo=mount.study()
    parts=seller()
    for ref,item in geo['installed'].items():
        assert item['code']==g.CASES[ref][0]
        assert item['part']==parts[item['code']]['part']
    src=[D/f for f in ('mount.py','grades_local.py','mainland.py','check.py','test_grade.py')]+SUPPLY
    src.extend([C/'board/T05_Return.kicad_pcb',C/'board/T05_Return.kicad_pro',
        C/'evidence/seal.json',C/'evidence/intent.json',C/'evidence/geometry.json',
        R/'control-ratings/lands.py',R/'bridge-support/offers.py',R/'shunt-parts/supplier.py',
        D.parent/'timing/copper.py',D.parent/'timing/charge.py'])
    return dict(scope='T05-C resistor study only',release=False,hardware_verified=False,
        payment_confirmed=False,delivery_confirmed=False,assembly_confirmed=False,ordered=False,
        sha256={str(p.relative_to(R.parent)):sha(p)for p in src},
        dimensions=geo,calculations=g.compare(geo),mainland=parts)


if __name__=='__main__':
    assert __debug__
    out=build()
    path=D/'results.json'
    text=json.dumps(out,ensure_ascii=False,indent=1,allow_nan=False)+'\n'
    if sys.argv[1:]==['--save']:path.write_text(text)
    elif sys.argv[1:]:raise SystemExit('Unexpected arguments')
    if path.read_text()!=text:raise RuntimeError('A source or calculation changed')
    print(out['dimensions']['checked_files'],'sealed files. Mainland observations',len(out['mainland']))
