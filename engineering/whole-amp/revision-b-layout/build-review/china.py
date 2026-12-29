"""Read only known public mainland listings. Stop on redirects or access problems."""
import time,subprocess,sys,re
from reconcile import *
sys.path.insert(0,str(L.parent/'revision-b/transition-fix'))
import market
def get():
    saved=E/'catalog.json'
    samples=read(saved)
    known={r['model']for r in samples}
    for row in sorted(table(E/'cost.csv'),key=lambda r:(bool(r['partial_cny']),r['mpn'])):
        m=re.fullmatch(r'https://item.szlcsc.com/(\d+).html',row['lead'])
        part=row['mpn']
        if part in known or not m:continue
        time.sleep(1.6)
        try:
            v=market.fetch(m[1],part)
        except AssertionError:
            print('No exact model match',part,flush=True);continue
        except (subprocess.CalledProcessError,ValueError,KeyError) as exc:
            print('Stopped at',part,type(exc).__name__,flush=True);break
        if row['code'] and row['code']!=v['record']['productCode']:
            print('Code differs',part,flush=True);continue
        samples.append(v)
        if len(samples)%10==0:print('Public item records',len(samples),flush=True)
    if len(samples)>len(known):
        saved.write_text(json.dumps(samples,indent=1,ensure_ascii=False)+'\n')
    print('Matched',len(samples))
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]==['--refresh']
    get()
