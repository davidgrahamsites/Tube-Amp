"""Verify maker sheet identities and line locations without saving PDFs."""
from pathlib import Path
from hashlib import sha256
import json
import re
import subprocess
import sys
import time

HERE=Path(__file__).resolve().parent
FILE=HERE/'sheets.json'
PAGES={
 'C394543':[2,3],
 'C861486':[2],
 'C47345134':[4,5],
 'C113826':[2],
 'C50767271':[7,8]}
EXTRA={
 '3296':'https://www.bourns.com/docs/Product-Datasheets/3296.pdf',
 'TI-BD':'https://www.ti.com/lit/an/sloa238a/sloa238a.pdf',
 'TI-DS':'https://www.ti.com/lit/ds/symlink/tpa3128d2.pdf'}


def paths():
    web={}
    for name in ('resistors.json','timing-parts.json'):
        for row in json.loads((HERE/name).read_bytes())['offers']:
            code=row['product']['productCode']
            if code in PAGES:web[code]=row['maker_sheet']
    assert set(web)==set(PAGES)
    return {**web,**EXTRA}


def check(key,url):
    data=subprocess.check_output(['curl','--silent','--fail','--show-error','--location',
             '--max-time','50',url])
    assert data.startswith(b'%PDF')
    source=subprocess.check_output(['pdftotext','-layout','-','-'],input=data).decode('utf-8',errors='replace')
    pages=source.split('\f')
    q=dict(url=url,sha256=sha256(data).hexdigest(),size_B=len(data),sheets=len(pages)-1)
    if key in PAGES:
        q['review_pages']=PAGES[key]
    words={'C394543':'PTFR0603','C861486':'25 ppm','C47345134':'30ppm',
           'C113826':'NP0','C50767271':'30ppm','3296':'3296','TI-BD':'TPA3128D2','TI-DS':'TPA3128D2'}
    assert words[key]in source
    if key=='C113826':
        print('NP0 coefficient',[(j,s.strip()[:110])for j,p in enumerate(pages,1)for s in p.splitlines()
              if re.search('ppm',s,re.I)][:3])
    return q


if __name__=='__main__':
    assert __debug__
    db=json.loads(FILE.read_bytes())if FILE.exists() else {}
    if '--refresh'in sys.argv or '--append'in sys.argv:
        for key,url in paths().items():
            if key in db and '--append'in sys.argv:continue
            db[key]=check(key,url)
            print(key,db[key]['size_B'],db[key]['sheets'],flush=True)
            FILE.write_text(json.dumps(db,indent=1)+'\n')
            time.sleep(1.5)
    assert {k:x['url']for k,x in db.items()}==paths()
    assert all(len(row['sha256'])==64 and row['size_B']>10000 for row in db.values())
    print('Checked',len(db),'maker links')
