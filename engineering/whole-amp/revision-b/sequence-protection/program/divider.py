"""Keep the programming ratio and the independent preamp guards separate."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
STORE=HERE/'evidence'
SEQUENCE=HERE.parent
BASE=SEQUENCE.parent
ARCHIVE=BASE/'evidence'
sys.path.insert(0,str(SEQUENCE))
import warm
from warm import p,ph,np

# Two 232 ohm parts in each of two parallel paths. Three parallel
# resistors per stage below ADJ, all fourteen stages in series.
UPPER=232
LOWER=(12*12000+2490+180)//3
assert LOWER==48890
LINES=(('RSET OUT ADJ 200',f'RSET OUT ADJ {UPPER}'),
       ('RLOW ADJ 0 42200.0',f'RLOW ADJ 0 {LOWER}'))
FALSE=dict(release=False,operation_authorized=False,hardware_verified=False,issued_change=False)

def edit(base):
    candidate=base
    for old,new in LINES:
        candidate=p.parallel.change(candidate,old,new)
    back=candidate
    for old,new in LINES:
        back=p.parallel.change(back,new,old)
    assert back==base
    for line in ('Rpreload b_pre 0 96900','Rtrim bias_out bias_min 21000',
          'Bfallback b_screen 0 I=max(0,V(b_screen)-10)/78400',
          'Boldmonitor b_screen 0 I=max(0,V(b_screen)-8)/76950',
          'RLOAD SPEAKER 0 8.0','BIPROG REGIN ADJ I=5e-05*max(0,min(1,V(REGIN,OUT)/3))'):
        assert candidate.splitlines().count(line)==1
    return candidate

def save(name,result,check):
    import json
    assert all(result[k] is v for k,v in FALSE.items())
    dest=STORE/name
    if check or dest.exists():assert ph.read(dest)==result
    else:
        dest.write_text(json.dumps(result,indent=1,ensure_ascii=False,allow_nan=False)+'\n')
        assert ph.read(dest)==result
