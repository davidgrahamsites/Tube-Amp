"""Bind the new layout to its receipts. Reuse the original copper and field readers."""
from pathlib import Path
import json,sys,hashlib
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
NATIVE=L/'early-review/power/PowerControl_B.kicad_pcb'
PARENT=L/'discharge-review/power/PowerControl_B.kicad_pcb'
SITE=L/'early-feed/evidence'
RECEIPT=SITE/'project.json'
CAN=L/'can-performance'
BASE=L/'clearance/evidence'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
HOLD=dict(release=False,hardware_verified=False,operation_authorized=False)


def check():
    previously=read(CAN/'evidence/project.json')
    record=read(RECEIPT)
    assert record['parent']==sha(CAN/'evidence/project.json')and previous_ok(previously)
    assert record['board_hash']==sha(NATIVE)and record['identity']==sha(SITE/'identity.json')
    assert record['checks']==previously['checks'] and record['checks']['pcb']['ignored_checks']==0
    assert all(record[k]==v for k,v in HOLD.items())
    return record['board_hash']


def previous_ok(record):
    return record['board_hash']==sha(PARENT) and not record['release'] and not record['hardware_verified']


def manifest(*sources):
    return dict(pcb_hash=check(),prior=sha(PARENT),inputs={str(p.relative_to(L)):sha(p)
        for p in [RECEIPT,Path(__file__),*sources]},**HOLD)


def save(name,result,compare=False,compact=True):
    path=E/name
    if not compare and not path.exists():
        blob=json.dumps(result,indent=None if compact else 1,separators=(',',':') if compact else None,allow_nan=False)
        path.write_text(blob+'\n')
    assert read(path)==json.loads(json.dumps(result,allow_nan=False))
    print('early_heat.py',name,'checked',flush=True)
