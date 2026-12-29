"""Translate solver windows to model captures. Exercise transfers and impossible data."""
import alternate_test as alt
import paired_port as dual
from test_port import specs,sha256,E
from fresh import Gate,Capture,Live,Status,Reading,MAX_CYCLE,TIMES_MS,SEQUENCES
from collections import Counter
from dataclasses import replace
from itertools import product
import json,sys

def data(pattern):
    source=(dual,alt)[pattern]
    ret=[]
    for i,case in enumerate(specs):
        row=json.loads(source.path(i).read_bytes())
        assert row['case']==list(case) and row['step_s']==2.e-6
        net=source.dual_net if pattern==0 else source.net
        assert sha256(net(case).encode()).hexdigest()==row['sha256']
        assert [m['end_ms']for m in row['marks']]==TIMES_MS
        assert row['bank_V']<.001 and row['choke_A']<1.e-6
        ret.append(row)
    return ret

def frame(row,cycle):
    marks=row['marks']
    pattern=SEQUENCES[(cycle-1)%2]
    def one(i,key):
        t=int(round(TIMES_MS[i]*1000))
        v=tuple(marks[i]['span_V'])
        m=tuple(marks[i]['span_mA'])
        return (Capture(True,True,1,(cycle,i),t-200,t,False,
                        Reading(key,cycle,i,TIMES_MS[i],v,m)),
                Live(pattern[i],True,v,m))
    return [tuple(one(i,key)for key in 'AB')for i in range(5)]

def replay(present,old,mode):
    # Compare actual ADC history, software relabeling and a false conversion marker.
    out=[]
    for now,prior in zip(present,old):
        pair=[]
        for (c,w),(previous,_) in zip(now,prior):
            if mode=='reused':
                trial=previous
            else:
                stamped=replace(previous.fresh,epoch=c.fresh.epoch)
                trial=replace(c if mode=='both' else previous,fresh=stamped)
            pair.append((trial,w))
        out.append(tuple(pair))
    return out

def evaluate(cycle,stream,transfer=(True,True,True,11000),loss=None):
    status=Status(cycle)
    g=Gate(cycle-1)
    assert g.start(cycle,status)
    for i,ob in enumerate(stream):
        g.observe(loss[1]if loss and loss[0]==i else status,ob)
    end=loss[1] if loss and loss[0]==5 else status
    good=g.finish(end,*transfer)
    assert not g.finish(status,True,True,True,11000)
    return good

def mutate(frames,i,side,replacement):
    s=frames.copy()
    s[i]=tuple(replacement if j==side else v for j,v in enumerate(s[i]))
    return s

def negatives(n,good,failures):
    counts=Counter()
    def reject(key,stream=good,**kw):
        assert not evaluate(n,stream,**kw),key
        counts[key]+=1
    for k in vars(Status(n)):
        bad=replace(Status(n),**{k:n-1 if k=='epoch' else False})
        for index in range(6):
            reject('status_lost',loss=(index,bad))
    for i in range(5):
        reject('missing',good[:i]+good[i+1:])
        reject('duplicate',good[:i+1]+good[i:])
        for j in (0,1):
            c,w=good[i][j]
            other=good[i][1-j][0]
            for name,fields in [('incomplete_clear',dict(cleared=False)),('ready_high',dict(low_seen=False)),
                ('missing_edge',dict(rises=0)),('extra_edge',dict(rises=2)),('wrong_cycle',dict(conversion=(n-1,i))),
                ('wrong_slot',dict(conversion=(n,i-1))),('short_window',dict(start_us=c.start_us+1)),
                ('late',dict(end_us=c.end_us+1)),('overrun',dict(overrun=True)),
                ('bad_data',dict(fresh=replace(c.fresh,voltage=(0,float('nan'))))),
                ('dead',dict(fresh=replace(c.fresh,alive=False))),('wrong_input',dict(fresh=other.fresh)),
                ('old_data',dict(fresh=replace(c.fresh,epoch=n-1)))]:
                reject(name,mutate(good,i,j,(replace(c,**fields),w)))
            for name,miss in [('no_witness',dict(observed=False)),('bad_level',dict(level=1)),
                              ('open_comparator',dict(voltage=(1.,55.))),('bad_readback',dict(milliamps=(-3.,3.)))]:
                reject(name,mutate(good,i,j,(c,replace(w,**miss))))
    for opts in [(False,True,True,11000),(True,False,True,11000),(True,True,False,11000),
                 (True,True,True,10999),(True,True,True,12001)]:
        reject('transfer',transfer=opts)
    for bad in failures:
        for j in (0,1):
            reject('single_side',[tuple(x if i==j else y for i,(x,y)in enumerate(zip(f,g)))for f,g in zip(bad,good)])
    return counts
