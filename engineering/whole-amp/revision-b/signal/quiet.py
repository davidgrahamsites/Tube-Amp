"""Test release from a quiet, already connected DC state independently of the J4 impact."""
from pathlib import Path
import json
import sys
from hashlib import sha256
import return_model as rm
import jack


def release(original,v,rise,skew,polarity=1):
    d=jack.build(original,'hold receivers',v,'settled')
    for lane,when in zip(('','B20'),(250,250+skew)):
        label=f'Vctl13{lane} cmd13{lane} island13{lane}'
        shape=(f'PWL(0 0 {when}u 0 {when+rise}u -18)' if polarity==1
               else f'PWL(0 -18 {when}u -18 {when+rise}u 0)')
        d=rm.trial.change(d,label+' 0',label+' '+shape)
    return d


def cases():
    for offset in (10,-10,0):
        yield offset,.1,0,1,.5
    for skew in (1,10):
        yield 10,.1,skew,1,.5
    for duration in (1,10,100,500):
        for sign in (1,-1):
            yield 10,duration,0,sign,.5
    yield 10,.1,0,-1,.5
    yield 10,.1,0,1,.25
    yield 10,.1,0,-1,.25


def main(folder):
    original,leg,y=rm.make(rm.original(folder))
    results=[]
    for i,(voltage,rise,skew,sign,step) in enumerate(cases()):
        deck=release(original,voltage,rise,skew,sign)
        key=sha256((rm.fixture_hash(deck)+str(step)+sha256(Path(jack.__file__).read_bytes()).hexdigest()).encode()).hexdigest()
        tmp=folder/f'quiet-{i}.json'
        if tmp.exists() and (row:=json.loads(tmp.read_text()))['key']==key:
            results.append(row)
            continue
        answer=jack.observe(deck,step)
        row=dict(key=key,offset_mV=voltage,transition_us=rise,skew_us=skew,release=sign==1,
                 deck=rm.fixture_hash(deck),step_us=step,**answer)
        tmp.write_text(json.dumps(row,allow_nan=False))
        results.append(row)
        print(i,voltage,rise,skew,sign,row['ranges']['all']['speaker_V'],row['ranges']['all']['speaker_J'],flush=True)
    data=dict(hardware_verified=False,rows=results,
       scope='A connected silent pedal and an already settled input at DC. Change both gate commands. Shift one release or compare simultaneous transitions. This does not establish the time required to settle after insertion. Never slow the fault response on the basis of a quiet release.')
    (rm.m.OUT/'quiet.json').write_text(json.dumps(data,allow_nan=False,indent=2)+'\n')


if __name__=='__main__':
    main(Path(sys.argv[1]))
