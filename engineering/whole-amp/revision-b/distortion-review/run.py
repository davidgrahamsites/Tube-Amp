"""Run one solver at a time. Hold raw data only inside the supplied model cache."""
import sys
from pathlib import Path
from capture import verified_deck,probe,record
from schedule import tests

def run(folder):
    original=verified_deck(folder)
    for i,(ch,level,step,end) in enumerate(tests(),1):
        x=record(folder,original,ch,level,step,end)
        print('done',i,ch,level,step,end,probe(x,end),flush=True)

if __name__=='__main__':
    run(Path(sys.argv[1]).resolve())
