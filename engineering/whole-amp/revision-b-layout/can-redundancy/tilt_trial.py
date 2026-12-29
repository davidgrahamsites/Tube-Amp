"""Replay only the rotated variant in a disposable tree."""
from tilt_check import *

if __name__=='__main__':
    print('tilt_trial.py · 1.8 degree branch and ground check',flush=True)
    assert verify()['refilled_hash']==REFERENCE
    with stage()as(out,r,external):
        separate.apply(out)
        apply(out)
        first=load_board(out/PCB)
        shift(out)
        print('rotated input',digest(out/PCB),flush=True)
        print('rotated precheck',check_route(load_board(out/PCB)),flush=True)
        drc=run(out)
        print("refilled",digest(out/PCB),flush=True)
        results=record(out,first,load_board(out/PCB),drc)
    assert not out.exists()and guard()==r
    for name,data in results.items():
        path=E/(name+'.json')
        if sys.argv[1:]==['--record']:
            path.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
        elif name!='rotated-drc':assert json.loads(json.dumps(data))==read(path)
    print('refilled',results['rotated-native']['native'])
