"""Check the existing mainland 33 kΩ pack and screen each of the twelve parts."""
from pathlib import Path
from math import sqrt,prod
import json,sys,re
from unittest.mock import patch
import circuit as c
from china import supplier

PART='FMP100JR-52-33K'
CODE='C1741915'
PAGE='1832696'
RECEIPT=c.STORE/'stock.json'
SOURCE='https://yageogroup.com/content/datasheet/asset/file/YAGEO-FMP_DATASHEET#page=3'
DOC=c.divider.BASE/'one-list.html'
LIMIT=350.
LOCAL=100.
POWER=(155.-LOCAL)/(155.-70.)
VIN=550.

def offer(capture):
    plan=json.loads(re.search('<script type="application/json" id="parts">(.*?)</script>',
                    DOC.read_text(),re.DOTALL)[1])
    item,=[r for r in plan if r['code']==CODE]
    assert item['mpn']==PART and int(item['extra'])>=2*c.COUNT
    if capture:
        with patch.dict(supplier.ITEMS,{PAGE:(PART,CODE)}):
            row=supplier.read_offer(PAGE)
    else:row=c.ph.read(RECEIPT)['offer']
    assert row['url']==item['url']
    a=row['product']
    assert a['productModel']==PART and a['productCode']==CODE
    assert a['hasStockNow']=='yes' and row['total']==row['Guangdong']+row['Jiangsu']
    assert row['total']>=2*c.COUNT and len(row['sha256'])==64
    return dict(offer=row,pack_plan=int(item['retail_pcs']),allocated=int(item['fit']),
        required=2*c.COUNT,possible_after=int(item['extra'])-2*c.COUNT,
        order=False,delivery_Shanghai=None,Alipay=None,WeChat_Pay=None,quote=False)

def check():
    # Distinct TCR, solder and 70 °C endurance values. These do not qualify a hot enclosure.
    tolerance=[.05,.0001*80,.0025+.05/c.VALUE,.02+.05/c.VALUE]
    dw=prod(1-z for z in tolerance)
    up=prod(1+z for z in tolerance)
    assert 1-c.ALLOW<dw<1<up<1+c.ALLOW
    lo=c.VALUE*(1-c.ALLOW)
    hi=c.VALUE*(1+c.ALLOW)
    limit=min(LIMIT,sqrt(POWER*lo))
    rows=[]
    for count in (6,5):
        rest=(count-1)*lo
        r=min(hi,max(lo,rest))
        p=VIN**2*r/(r+rest)**2
        v=VIN*hi/(hi+rest)
        assert p<POWER and v<limit
        rows.append(dict(parts=count,max_W=p,max_V=v,max_local_C=155.-85.*p))
    return dict(nameplate_W=1,hot_limit_W=POWER,local_C=LOCAL,test_V=VIN,
        rated_working_V=LIMIT,hot_working_V=limit,voltages=rows,
        factors=tolerance,relative_min=dw,relative_max=up,screen=c.ALLOW,
        nominal_ohm=c.NOM,intact_min_ohm=c.LOW,intact_max_ohm=c.HIGH,
        one_short_min_ohm=c.SHORT,one_open_V=VIN)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    capture='--capture'in sys.argv
    if capture and RECEIPT.exists():raise SystemExit('Keep the dated mainland reading')
    sources={z.name:c.ph.sha(z)for z in (Path(__file__),Path(c.__file__),Path(supplier.__file__))}
    doc=dict(**c.FALSE,**offer(capture),datasheet=SOURCE,bounds=check(),sources=sources)
    c.write('stock.json',doc,not capture)
    print('stock.py',doc['offer']['total'],doc['possible_after'],doc['bounds'])
