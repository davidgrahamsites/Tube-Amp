"""Drive the actual F input signal through a continuous switched bridge. Keep the whole receiving circuit."""
from pathlib import Path
from unittest.mock import patch
import sys
import long_f as e
import pulse_trace as trace
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'revision-e/analysis'))
import cycle_values as levels
from long_f import select,sha,board,load,STEPS,COUNT


def prepare(work,tag,member,khz,step):
    name,label,folder=select(work,tag,member)
    assert (member,khz) in ((1,376),(2,424)) and step in (5,8)
    with board(tag,member,label):
        info,deck,t,w=load(name)
        src,ta,ys=e.analog.read_source(folder,label,STEPS,COUNT)
        assert src['raw']==info['trace'] and src['initial_abs_V']<.0005
        assert src['script']==trace.h.rm.fixture_hash(e.isolate(deck))
        switched,mid,pulse,area=trace.hold.deck_for(deck,ta,ys,khz,COUNT)
    ident=f'continuous-{label}-{khz}-{step}'
    inputs={**trace.CODE,**{p.name:sha(p)for p in (Path(__file__),Path(levels.__file__),Path(e.__file__))}}
    job=dict(tag=ident,code=inputs,fixture=trace.h.rm.fixture_hash(switched),analog=src,carrier=khz,ns=step,steps=STEPS,
        cycles=COUNT,pulses=len(mid),area_error_V=area,hardware_verified=False,operation_authorized=False,release=False)
    return job,switched,name.parent/(ident+'.json'),(info,deck,mid,pulse)


def run(work,params,check,pilot):
    job,deck,path,_=prepare(work,*params)
    if pilot:
        trace.simulate(deck,job,path,True)
        print('continuous_f.py tested startup',job['tag'],flush=True)
        return
    if not check and not path.exists():
        sample=levels.Reader(trace.h.SP,path,job)
        with patch.object(trace.h.SP,'vector',sample):trace.simulate(deck,job,path)
        sample.save()
    trace.verify(path,job)
    result=levels.verify(path)
    print('continuous_f.py',job['tag'],len(result),min(x['margin_V'] for x in result[13:]),flush=True)


def parse(label):
    tag,member,hz,step=label.split(':')
    return tag,int(member),int(hz),int(step)


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]),parse(sys.argv[2]),'--check'in sys.argv,'--pilot'in sys.argv)
