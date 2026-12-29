"""Run only the requested choice, one KiCad invocation at a time."""
from wide_check import *
import argparse,json

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--neck',type=float,choices=WIDTHS,default=SELECTED)
    cli.add_argument('--record',action='store_true')
    opt=cli.parse_args()
    w=opt.neck
    print('wide_trial.py','neck',w,flush=True)
    with stage()as(out,r,dependencies):
        tilt.prepare(out)
        first=load_board(out/PCB)
        wide.apply(out,w)
        pre=digest(out/PCB)
        print('pre',pre,screen(first,w),flush=True)
        drc=run(out)
        print('refilled',digest(out/PCB),flush=True)
        receipt=audit(first,load_board(out/PCB),out,w,pre,drc)
    assert guard()==r and not out.exists()
    dest=E/('wide-%03d.json'%round(w*100))
    if opt.record:dest.write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')
    else:
        saved=read(dest)
        for item in [saved,receipt]:item['native_checks'].pop('date',None)
        assert saved==json.loads(json.dumps(receipt))
    print('verified',receipt['native'],receipt['track_counts'],receipt['tallies']['trace'])
