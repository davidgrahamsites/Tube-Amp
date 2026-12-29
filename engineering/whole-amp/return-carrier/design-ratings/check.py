"""Read immutable upstream evidence and check local artifacts."""
import csv,io,sys,json
from decimal import Decimal
from physical import KROOT,compare
from catalog import crosswalk
from rating import rating
from led_parts import supplement

def build():
    circuit,ports=compare()
    rows=crosswalk(circuit)
    counted=[r for r in rows if r['reference_CNY']]
    assert len(rows)==61 and len(counted)==59
    assert sum(r['count']for r in counted)==272
    assert {r['refs']for r in rows if r['status']=='FIT example'}=={'C6','C9'}
    total=sum(Decimal(r['reference_CNY']) for r in counted)
    assert all(r['date'] and r['url'] for r in counted)
    data=dict(K_connectors=ports,K_groups=len(rows),priced_groups=len(counted),
              display_extension_CNY=str(total),**rating(),bench_verified=False,release=False,order=False)
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    led=supplement(circuit,rows,data)
    return {'led.json':json.dumps(led,indent=2,allow_nan=False)+'\n','parts.csv':f.getvalue(),'summary.json':json.dumps(data,indent=2,allow_nan=False)+'\n'}

if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--save'],['--check'])
    for key,txt in build().items():
        p=KROOT/'design-ratings/evidence'/key
        if sys.argv[1]=='--save':p.write_text(txt)
        assert p.read_text()==txt
    print('G and K identities, 291 K positions, 59 price matches and supply checks passed.')
