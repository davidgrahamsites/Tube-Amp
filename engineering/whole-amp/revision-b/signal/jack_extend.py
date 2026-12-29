"""Vary the J4 contact order and coupling preload. Keep both return receivers muted in advance."""
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch
import sys
import json
import jack_preset as trial
from jack_preset import event,rm

# Choose the trial set before comparing peaks. Retain a no-charge control and a long-source control.
def cases():
    for v in (10,-10):
        for t in (15,22,25):yield 'insert',v,1000,t,0,2
    for q in (100,-100):yield 'insert',10,1000,25,q,2
    for mode in ('remove','bounce','overlap','short','power_loss'):
        yield mode,10,1000,25,0,2
    yield 'insert',10,10000,25,0,2
    yield 'insert',50,1000,25,0,2
    yield 'insert',10,1000,25,0,.5
    yield 'remove',10,1000,25,0,.5


def run(folder):
    base,leg,vrms,sources=trial.setup(folder)
    sources[Path(__file__).name]=sha256(Path(__file__).read_bytes()).hexdigest()
    original=event.jack.build
    def build(d,action,dc,old):
        assert old=='insert' and action=='hold receivers'
        deck=original(d,action,dc,mode)
        assert deck.count('Rpedal pedal cable 1k')==1
        return deck.replace('Rpedal pedal cable 1k',f'Rpedal pedal cable {source}')
    data=[]
    for mode,v,source,opened,q,step in cases():
        print('event',mode,source,flush=True)
        params=(v,330,q,1,step,opened,30)
        with patch.object(event.jack,'build',build):
            result=trial.run_one(folder,base,params,sources)
        data.append(dict(event=mode,source_ohm=source,**result))
    assert len(data)==17
    out=dict(release=False,hardware_verified=False,rows=data,sources=sources,
        scope='Same shunts and J4 fixture. The 330 ohm temporary path is already closed. Vary opening time and source resistance. Compare at the 30 ms release. Capture through 36 ms. The 50 mV case is a stress example. A model peak is not an audibility limit.')
    (event.E/'jack-extended.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':run(Path(sys.argv[1]))
