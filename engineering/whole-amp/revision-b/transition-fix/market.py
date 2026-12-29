"""Read named public mainland catalog pages. No quotes, login, checkout or communication."""
from pathlib import Path
from hashlib import sha256
from datetime import datetime,timezone
import sys,json,subprocess,time

D=Path(__file__).resolve().parent
sys.path.insert(1,str(D.parent/'shunt-parts'))
from supplier import PublicItem

def fetch(code,expect):
    url=f'https://item.szlcsc.com/{code}.html'
    s=subprocess.run(['curl','-fsS','--compressed','--max-time','15',url],capture_output=True,check=True)
    p=PublicItem()
    p.feed(s.stdout.decode())
    q=json.loads(''.join(p.fragments))['props']['pageProps']
    w=q['webData']
    i=w['productRecord']
    assert str(i['productId'])==str(code) and i['productModel']==expect
    k=('productModel','productCode','productName','encapsulationModel','productUnit',
       'minBuyNumber','theRatio','convesionRatio','hasStockNow')
    m=(w.get('pdfFileDetailVO')or{}).get('fileUrl')
    return dict(model=expect,page=url,record={r:i.get(r)for r in k},sha=sha256(s.stdout).hexdigest(),
        checked=datetime.now(timezone.utc).isoformat(timespec='seconds'),generated=q['pageGeneratedAt'],
        display_CNY=q['price'] if i.get('isShowPrice') else None,Guangdong=w.get('gdWarehouseStockNumber'),
        Jiangsu=w.get('jsWarehouseStockNumber'),total=w['totalStockNumber'],
        sheet='https://atta.szlcsc.com'+m if m else None)


CANDIDATES={'418638':'AQY221N2S','762428':'AQY221N2SX','124693':'RC0603FR-074M7L',
            '4434724':'CC0805FPNPO9BN471','21982370':'0805CG471F500NT',
            '102113':'CR0603FA2492G','4863238':'AF0603FR-0724K9L',
            '921420':'RT0603BRD0710RL','149602':'AC0603FR-0710RL',
            '7439728':'A6H-2102','112001':'RT0603BRD071KL',
            '4849316':'TNPW0603499RBEEN','2181887':'TNPW0603499RBYEN',
            '2571882':'RN73R1JTTD4990B25','696186':'TD03G4990BT',
            '6887286':'AT0603BRE07499RL','4832205':'MCT06030D4990BP500',
            '2166799':'ERA-8AEB4990V','4879350':'TNPW1206499RBYTA',
            '4650806':'TNPW1206499RBEEN'}

if __name__=='__main__':
    if sys.argv[1:]!=['--sample']:raise SystemExit('Explicit --sample required for public page checks')
    p=D/'offers.json'
    rows=json.loads(p.read_bytes())['rows'] if p.exists() else []
    for ident,m in CANDIDATES.items():
        if any(x['model']==m for x in rows):continue
        if rows:time.sleep(1.5)
        row=fetch(ident,m)
        print(m,row['record']['productCode'],row['total'],row['display_CNY'],flush=True)
        rows.append(row)
    p.write_text(json.dumps(dict(rows=rows,quote=False,order=False,checkout=False,payment=False),
                         ensure_ascii=False,indent=1)+'\n')
