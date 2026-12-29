"""Keep compact receipts for both native trials. No changing the original or the trial."""
from pathlib import Path
import sys,json
import pitch as p
import branch as f
import string_route as r
E=p.HERE/'evidence'
BASE=p.read(p.RECORD)
HOLD=dict(hardware_verified=False,operation_authorized=False,release=False)


def outcome(root,three):
    checks={}
    for mode in ('drc','erc'):
        data=p.read(root/(mode+'.json'))
        assert data['kicad_version']==BASE['kicad']
        if mode=='drc':
            assert all(data[key]==[]for key in ('unconnected_items','violations','schematic_parity','ignored_checks'))
        else:
            assert len(data['sheets'])==26 and all(not sheet['violations'] for sheet in data['sheets'])
            assert [i['key']for i in data['ignored_checks']]==BASE['checks']['sch']['inherited_ignored']
        checks[mode]=data
    origin=p.read(root/'origin.json')
    assert origin['factory']==p.sha(Path(p.__file__)) and origin['receipt']==p.sha(p.RECORD)
    if three:
        stage=p.read(root/'string.json')
        assert stage['code']=={q.name:p.sha(q)for q in (Path(p.__file__),Path(f.__file__),Path(r.__file__))}
        origin.update(stage)
    return dict(parent=BASE['board_hash'],board=p.sha(root/p.BOARD),origin=origin,checks=checks,**HOLD)


def issue(name,doc,check):
    target=E/(name+'.json')
    out=json.dumps(doc,indent=1,allow_nan=False)+'\n'
    if not check and not target.exists():target.write_text(out)
    assert target.read_text()==out
    print('trials.py',name,'verified')


if __name__=='__main__':
    assert __debug__
    p.verify()
    for i,name in enumerate(['pitch-40','three-path']):
        issue(name,outcome(Path(sys.argv[1+i]),bool(i)),'--check'in sys.argv)
