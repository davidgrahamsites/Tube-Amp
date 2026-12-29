"""Separate three-part load candidate. Keep the original detector networks in place."""
from pathlib import Path
from math import sqrt
from unittest.mock import patch
import json,re,sys
from china import supplier
from divider import FALSE,STORE,BASE,save,ph

DOC=BASE/'one-list.html'
ITEMS={'528550':('MF0207FTE52-470K','C513723'),'528482':('MF0207FTE52-220K','C513655')}
VALUES=(470000,470000,220000)
TOTAL=sum(VALUES)
TOL=.05
MAX_R=TOTAL*(1+TOL)
RATED=.6
LIMIT=350
HOT=RATED*(155-100)/(155-70)
VOLTAGE=300
SHEET='https://yageogroup.com/content/datasheet/asset/file/YAGEO-MF0_DATASHEET#page=3'

def stock(read):
    if read:
        with patch.dict(supplier.ITEMS,ITEMS):
            rows=[supplier.read_offer(k)for k in ITEMS]
    else:
        rows=ph.read(STORE/'extra-load.json')['offers']
    packs=json.loads(re.search('<script type="application/json" id="parts">(.*?)</script>',
                      DOC.read_text(),re.DOTALL)[1])
    summary=[]
    for item,offer,n in zip(ITEMS,rows,(2,1),strict=True):
        mpn,code=ITEMS[item]
        sku=offer['product']
        assert (sku['productModel'],sku['productCode'])==ITEMS[item]
        assert sku['hasStockNow']=='yes' and offer['total']>=n
        assert offer['total']==offer['Guangdong']+offer['Jiangsu']
        entry,=[q for q in packs if q['code']==code]
        assert entry['mpn']==mpn and int(entry['extra'])>=n
        summary.append(dict(model=mpn,code=code,required=n,listed=offer['total'],
             prior_allocated=int(entry['fit']),estimated_pack=int(entry['retail_pcs']),
             hypothetical_spares_after=int(entry['extra'])-n))
    return rows,summary

def load():
    rows=[]
    for failure in (None,0,1,2):
        for i,r in enumerate(VALUES):
            if i==failure:continue
            rest=sum(v for j,v in enumerate(VALUES)if j not in (i,failure))
            other=rest*(1-TOL)
            lo,hi=r*(1-TOL),r*(1+TOL)
            peak=min(hi,max(lo,other))
            power=VOLTAGE**2*peak/(peak+other)**2
            voltage=VOLTAGE*hi/(hi+other)
            assert power<HOT and voltage<min(LIMIT,sqrt(HOT*lo))
            rows.append(dict(shorted_index=failure,part=i,ohm=r,maximum_W=power,maximum_V=voltage))
    assert len(rows)==9
    current=267.11/TOTAL
    return dict(nominal_ohm=TOTAL,weakest_ohm=MAX_R,series_ohm=VALUES,
       nominal_A=current,nominal_W=267.11*current,minimum_with_one_short_ohm=(TOTAL-max(VALUES))*(1-TOL),
       one_open_A=0.,per_chip_at_100C_W=HOT,working_V=LIMIT,endpoints=rows,
       peak_W=max(r['maximum_W']for r in rows),peak_V=max(r['maximum_V']for r in rows))

def run(capture):
    rows,summary=stock(capture)
    case=load()
    case['series_ohm']=list(case['series_ohm'])
    return dict(**FALSE,offers=rows,listing=summary,load=case,manufacturer=SHEET,
       purchase=False,quote=False,Shanghai_delivery=None,WeChat_Pay=None,Alipay=None,price_tier=None,
       inputs={p.name:ph.sha(p)for p in (Path(__file__),Path(supplier.__file__))})

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    capture='--capture'in sys.argv
    if capture and (STORE/'extra-load.json').exists():raise SystemExit('Keep the dated catalog receipt.')
    result=run(capture)
    save('extra-load.json',result,not capture)
    print(result['listing'])
    print(result['load']['peak_W'],result['load']['peak_V'])
