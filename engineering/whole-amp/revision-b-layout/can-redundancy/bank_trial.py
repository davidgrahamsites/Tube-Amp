"""Run the KiCad audit after a local shape precheck. Discard all temporary native files."""
from bank import *
import precheck,return_check

if __name__=='__main__':
    previous=verify()
    with stage()as (out,record,external):
        separate.apply(out)
        assert digest(out/PCB)==previous['prefill_hash']
        first=load_board(out/PCB)
        precheck.screen(first)
        apply(out)
        pre=digest(out/PCB)
        report=run(out)
        final=load_board(out/PCB)
        print('new',digest(out/PCB),len(final.tracks),'pre',pre,flush=True)
        return_check.inspect(first,final)
