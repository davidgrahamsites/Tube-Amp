"""Exercise the drawing checks and blank-record safeguard without modifying project data."""
import csv
from collections import defaultdict,Counter
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json

import register
import records
import cards


def require_error(fn,error=AssertionError):
    try:
        fn()
    except error:
        return
    raise AssertionError('The negative control passed.')


class Change(records.Inputs):
    def __init__(self,path,change):
        super().__init__()
        self.path=path
        self.change=change

    def read(self,name):
        rows=super().read(name)
        if name==self.path:
            self.change(rows)
        return rows


def altered(name,change):
    require_error(lambda:cards.plan(Change(name,change)))


def run():
    register.write()
    src=records.Inputs()
    rows=src.read(register.OUT)
    assert len(rows)==len({r['id'] for r in rows})==2181
    meta=src.read(register.META)
    assert meta['register_sha256']==src.hashes[register.OUT]
    assert not any(meta[k] for k in ('power_authorized','assembly_released','hardware_verified','completed'))
    assert all(not r[k] for r in rows for k in register.DEPTH)
    assert not any(v.startswith(('=', '+', '-', '@', '\t','\r')) for r in rows for v in r.values())
    netlists=defaultdict(set)
    for row in rows:
        if row['group']=='Trace':
            net,nodes=row['reference'].split(' | ')
            netlists[row['location'],net[4:]].update(nodes.split(' to '))
    ref={(records.NAMES[r['drawing']],r['net']):set(r['positions'].split()) for r in src.read('conductor-ledger.csv')}
    assert ref==netlists and len(ref)==259
    sockets={r['location']:r['reference'] for r in rows if r['group']=='Socket pin'}
    assert set(sockets)=={f'V{v}.{n}' for v in (5,6) for n in range(1,9)}
    assert 'R36' in sockets['V5.5'] and 'R37' in sockets['V6.5']
    assert {r['location'] for r in rows if r['group']=='Shunt'}=={'R110','R111'}
    altered('one-uses.csv',lambda a:next(q for q in a if q['ref']=='R36').update(use='wrong tube at V6 pin 5'))
    altered('one-unresolved.csv',lambda a:next(q for q in a if q['group']=='Cathode protection').update(count='1'))
    assert {r['location'].split()[-1]:r['reference'].split()[2] for r in rows if r['group']=='Termination'}=={
        'C29.1':'R501.1','C29.2':'R502.2','C30.1':'R546.1','C30.2':'R549.2'}
    assert len({r['location'] for r in rows if r['group']=='Voltage'})==12
    altered('package-gaps.csv',lambda a:a.remove(next(q for q in a if q['ref']=='R549')))
    altered('package-gaps.csv',lambda a:next(q for q in a if q['ref']=='R547').update(ref='R544'))
    assert Counter(r['location'] for r in rows if r['group']=='Common')==Counter(['RV2','RV6','RV7','RV9','JM902'])
    for tag,key in [('JR6.3','-15V'),('JR6.4','+12V'),('JR7.4','WET_ENABLE'),('RV602.2','PANEL_WIPER')]:
        r,=[q for q in rows if q['location']==tag]
        assert key in r['reference']
    altered('wire-check.csv',lambda a:next(q for q in a if q['Drawing contact']=='JR6.4').update(Net='-15V'))
    altered('wire-check.csv',lambda a:a.pop())
    altered('wire-check.csv',lambda a:next(q for q in a if q['Drawing contact']=='JM036.3').update(Net='GND'))
    altered('panel-ends.csv',lambda a:next(q for q in a if q['control']=='RV602').update(current_net='WET_TOP'))
    altered('reverb-packages.json',lambda d:next(q for q in d['parts'] if q['ref']=='NT630')['pins'].update({'2':'PICKUP_REF'}))
    altered('conductor-ledger.csv',lambda a:a[0].update(positions='U1.1'))
    altered('one-uses.csv',lambda a:a[0].update(count='2'))
    altered('one-uses.csv',lambda a:next(q for q in a if q['mpn']=='08055A821FAT2A').update(mpn='0805CG821J500NT'))
    altered('wire-check.csv',lambda a:next(q for q in a if q['Drawing contact']=='Additional branch').update(Net='Wrong branch'))
    altered('wire-map.json',lambda a:a['interfaces']['JR6']['far_ends'].__setitem__(3,'JC003 branch'))
    altered('panel-ends.csv',lambda a:a.pop(0))
    with TemporaryDirectory() as temp:
        path=Path(temp)/'inspection.csv'
        path.write_bytes((records.E/register.OUT).read_bytes())
        register.check_blank(path)
        rows[0]['actual_result']='Keep this inspection'
        path.write_bytes(register.emit({r['id']:r for r in rows}))
        prev=sha256(path.read_bytes()).hexdigest()
        require_error(lambda:register.check_blank(path),ValueError)
        assert sha256(path.read_bytes()).hexdigest()==prev
    print('Checked all 259 net memberships, the five common pairs, 15 rejected data changes and preservation of filled records.')


if __name__=='__main__':
    run()
