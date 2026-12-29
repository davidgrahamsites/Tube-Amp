"""Test four parallel pairs per feed. This is separate from the six-body string."""
from pathlib import Path
from math import prod,sqrt
from unittest.mock import patch
import re,json,sys
import circuit as c
import stock
from stock import supplier

CODE='C3456483'
PART='FMP200JR-52-100K'
PAGE='4023007'
FILE='paired-bodies.json'
R=100000.
SELECTED=99000.
LIMIT=500.
WATTS=2.
HOT=WATTS*(155.-100.)/85.
V=550.
LOW=R*(1-c.ALLOW)
HIGH=R*(1+c.ALLOW)

def purchase(raw):
    packs=json.loads(re.search('<script type="application/json" id="parts">(.*?)</script>',
                   stock.DOC.read_text(),re.DOTALL)[1])
    row,=[q for q in packs if q['code']==CODE]
    assert row['mpn']==PART and row['url']==raw['url']
    data=raw['product']
    assert data['productCode']==CODE and data['productModel']==PART
    assert raw['total']==raw['Guangdong']+raw['Jiangsu'] and raw['total']>=16
    assert data['hasStockNow']=='yes' and len(raw['sha256'])==64
    prior=int(row['retail_pcs'])
    step=int(row['step'])
    count=int(row['fit'])+16
    updated=((count+step-1)//step)*step
    return dict(catalog=raw,pack_step=step,old_pack=prior,needed_for_one_amp=count,
        new_pack=updated,extra_quantity=updated-prior,selection_yield=None,
        order=False,price_tier=None,Shanghai_delivery=None,Alipay=None,WeChat_Pay=None)

def cases():
    out=[]
    # A short bypasses a complete group. One open leaves the parallel mate.
    for stage in [None,*range(4)]:
        for failure in (['healthy']if stage is None else ['short','open']):
            counts=[2]*4
            if stage is not None:counts[stage]=0 if failure=='short'else 1
            total=sum(1/x for x in counts if x)
            fields=[]
            for i,n in enumerate(counts):
                if not n:continue
                # S is the least series resistance outside this group. The
                # other parallel branch, if any, takes its largest resistance.
                s=sum(LOW/m for j,m in enumerate(counts)if j!=i and m)
                a=1+s*(n-1)/HIGH
                peak=min(HIGH,max(LOW,s/a))
                vmax=V/(a+s/HIGH)
                p=V**2*peak/(peak*a+s)**2
                limit=min(LIMIT,sqrt(HOT*LOW))
                assert vmax<limit and p<HOT
                fields.append(dict(group=i,remaining=n,max_V=vmax,max_W=p,
                      minimum_V_limit=limit))
            out.append(dict(failure=failure,group=stage,parts_in_parallel=counts,
                assembly_ohm=R*total,selected_ohm=SELECTED*total,
                weak_ohm=HIGH*total,strong_ohm=LOW*total,
                body_checks=fields))
    return out

def build(offer):
    rows=cases()
    full=[q for x in rows for q in x['body_checks']]
    assert len(rows)==9 and len(full)==32
    select=[.005,.008,.02+.05/SELECTED]
    drift=[prod(1+k*e for e in select)for k in (-1,1)]
    assert 2*SELECTED==c.NOM and 1-c.ALLOW<drift[0]<drift[1]<1+c.ALLOW
    assert SELECTED*drift[0]>=LOW and SELECTED*drift[1]<=HIGH
    src=[Path(__file__),Path(c.__file__),Path(stock.__file__),Path(supplier.__file__)]
    return dict(**c.FALSE,**purchase(offer),sources={p.name:c.ph.sha(p)for p in src},
       sheet=stock.SOURCE,nameplate_W=WATTS,available_W=HOT,assembly_ohm=R,
       selected_ohm=SELECTED,nominal_feed_ohm=2*R,selected_feed_ohm=2*SELECTED,
       tolerance=c.ALLOW,selected_postassembly=select[0],selected_range=drift,
       healthy_ohm=[2*LOW,2*HIGH],after_open_ohm=[2.5*LOW,2.5*HIGH],
       after_short_ohm=[1.5*LOW,1.5*HIGH],applied_V=V,rows=rows,
       peak_W=max(x['max_W']for x in full),peak_V=max(x['max_V']for x in full))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    capture='--capture'in sys.argv
    if capture:
        if (c.STORE/FILE).exists():raise SystemExit('Keep the first dated catalog reading')
        with patch.dict(supplier.ITEMS,{PAGE:(PART,CODE)}):offer=supplier.read_offer(PAGE)
    else:offer=c.ph.read(c.STORE/FILE)['catalog']
    data=build(offer)
    c.write(FILE,data,not capture)
    print('paired_bodies.py',offer['total'],data['new_pack'],data['peak_W'],data['peak_V'],data['selected_range'])
