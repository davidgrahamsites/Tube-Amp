"""Read the signed T05 boundary and identify the corresponding current paths."""
from pathlib import Path
import json,csv,hashlib
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
WHOLE=HERE.parents[2]
T=WHOLE/'return-carrier'
D=T/'design-review/evidence'
R=T/'design-ratings/evidence'
G=T/'revision-g/transitions/evidence'
COLD=G/'cold.csv'

def get(f):
    return json.loads(f.read_bytes())

def rows(f):
    with f.open(newline='',encoding='utf-8-sig') as file:
        return list(csv.DictReader(file))

def inputs():
    src=[D/'design.json',D/'guard.json',D/'driver.csv',R/'led.json',COLD,R/'summary.json',WHOLE/'revision-b/return-control/evidence/results.json',
         WHOLE/'revision-b/return-safing/evidence/limits.json',G/'summary.json']
    status,guard=get(src[0]),get(src[1])
    led=get(src[3])
    fork={row['reference']:row for row in rows(src[2])}
    assert len(fork)==334 and status['source_fault_pass'] is False
    assert fork['U10']['pin_assignment']=='1=ISET | 2=IOUT | 3=VP'
    assert fork['J2']['pin_assignment']=='1=RAW | 2=GND'
    assert fork['J4']['pin_assignment']=='1=E_SEND | 2=E'
    assert fork['R258']['design_value']=='33000 ohm'
    bank={k:int(v['design_value'].split()[0]) for k,v in fork.items()
          if v['pin_assignment']=='1=IREF | 2=LED1'}
    out={k:int(v['design_value'].split()[0]) for k,v in fork.items()
         if v['pin_assignment']=='1=IOUT | 2=IREF'}
    assert len(bank)==20 and sorted(bank.values())==[10000]*18+[22000,33000]
    assert len(out)==22 and set(out.values())=={1000}
    assert led['healthy']['Rset_ohm']==27100
    assert abs(led['shorted_upper_J2_mA']+status['guard_extra_mA']-status['source_fault_envelope_mA'])<1e-8
    assert 0<guard['with_ramp_uA']<3000
    return dict(feed=get(src[5]),base=status,guard=guard,led=led,bank=bank,out=out,
                source={str(s.relative_to(WHOLE)):hashlib.sha256(s.read_bytes()).hexdigest()for s in src})
