"""Run the separate catch and discharge overlays together in a disposable copy."""
from pathlib import Path
import re,math,sys,subprocess
from hashlib import sha256

HERE=Path(__file__).resolve().parent
L=HERE.parent
OFFSET=L/'can-offset'
sys.path.insert(0,str(OFFSET))
from staging import guard,stage,PCB,CACHE,digest,read,CLI,SOURCE
import overlay,separate
from shapely import LineString,Point
from loopviz.io.base import load_board

CHECKS=OFFSET/'evidence/checks.json'
REFERENCE='47999137e25a9e4f2fccab5b33d358ecdf9286beb8d0afc71a7b4345e7db60db'
E=HERE/'evidence'
W=.40
OLD=('B_RAW','F.Cu',.9,(155.625,100.),(155.625,87.))


def verify():
    original=guard()
    cert=read(CHECKS)
    assert cert['refilled_hash']==REFERENCE and cert['source_hash']==original['board_hash']
    assert all(digest(OFFSET/k)==v for k,v in cert['factory'].items()) and cert['exit_code']==0
    assert not any(cert[k]for k in ['release','hardware_verified','operation_authorized'])
    return cert


def run(stage):
    target=stage/PCB
    assert target.resolve().is_relative_to(CACHE)
    output=stage/'bank-drc.json'
    args=[CLI,'pcb','drc','--all-track-errors','--schematic-parity','--severity-all',
          '--refill-zones','--save-board','--exit-code-violations','--format','json','-o',output,target]
    cli=subprocess.run(args,capture_output=True,text=True,timeout=600)
    if cli.returncode not in (0,5)or not output.is_file():raise RuntimeError([cli.returncode,cli.stderr,cli.stdout])
    report=read(output)
    print('bank_trial.py · KiCad exit',cli.returncode,flush=True)
    assert report['ignored_checks']==[]and set(report['included_severities'])=={'warning','error','exclusion'}
    for k in ('violations','unconnected_items','schematic_parity'):
        print(k,len(report[k]))
        for m in report[k][:5]:print(m['description'],[v['description']for v in m.get('items',[])])
    if cli.returncode:raise SystemExit(cli.returncode)
    assert not any(report[k]for k in ('violations','unconnected_items','schematic_parity'))
    return report


def path():
    # Tangent around D510.2. Split the available spare equally with the C30 milled slot.
    x,y=198.1,59.76
    dx,dy=206.68-x,61.50126-y
    free=math.hypot(dx,dy)-(1.15+5.5+.65+1+W)
    r=1.15+5.5+W/2+free/2
    t=math.atan2(dy,dx)
    def bend(a,b):
        c=(a+b)/2
        z=r/math.cos((b-a)/2)
        return x+z*math.cos(c),y+z*math.sin(c)
    h=x+r
    xy=[(211.5,56.5),(209.35,58.65),(205.875,58.65),(h,58.65+205.875-h),
        bend(0,t),bend(t,math.pi/6),bend(math.pi/6,math.pi/4),(201.75,x+y+r*math.sqrt(2)-201.75),
        (201.75,75.25),(199.5,77.5),(170.5,77.5),(155.625,92.375),(155.625,100.)]
    return [tuple(round(a,6)for a in p)for p in xy]


def added():
    xy=path()
    for a,b in zip(xy,xy[1:]):yield 'B_RAW','In3.Cu',W,a,b


def apply(out):
    native=out/PCB
    assert native.resolve().is_relative_to(CACHE) and digest(native)in {verify()['prefill_hash'],REFERENCE}
    def wire(m):
        row=m[0]
        def field(k):return re.search(r'\('+k+r' ([^)]+)\)',row)[1].strip('"')
        def xy(k):return tuple(map(float,field(k).split()))
        key=(field('net'),field('layer'),float(field('width')),xy('start'),xy('end'))
        if overlay.key(key)!=overlay.key(OLD):return row
        replaced.append(key)
        return ''.join(overlay.render(u)for u in added())
    replaced=[]
    board=re.sub(r'\n\t\(segment\b[\s\S]*?\n\t\)',wire,native.read_text())
    assert len(replaced)==1
    native.write_text(board)
