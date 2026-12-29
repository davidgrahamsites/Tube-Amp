"""Check the offline event comparisons with simulated timestamps and disposable files."""
from hashlib import sha256
from copy import deepcopy
from pathlib import Path
from itertools import combinations_with_replacement,product
from tempfile import TemporaryDirectory
import sys
import json
import action_timing as model
import test_source

E=Path(__file__).resolve().parents[1]/'evidence'


def controls():
    pairs=list(map(list,combinations_with_replacement(range(-3,5),2)))
    for a,b in product(pairs,repeat=2):
        diffs=[x-y for x in range(a[0],a[1]+1) for y in range(b[0],b[1]+1)]
        d=model.subtract(a,b)
        assert [min(diffs),max(diffs)]==d
        status=model.compare(d,3)
        expected=('reversed' if all(t<0 for t in diffs) else 'order unresolved' if any(t<0 for t in diffs)
          else 'late' if all(t>3 for t in diffs) else 'limit unresolved' if any(t>3 for t in diffs)
          else 'inside model interval')
        assert expected==status
    return len(pairs)**2


def check():
    meta,src=test_source.sample()
    with TemporaryDirectory() as folder:
        p=Path(folder)
        data,info,trace,markers=[p/n for n in ('source.csv','metadata.json','trace.txt','markers.json')]
        data.write_text(src)
        info.write_text(json.dumps(meta))
        trace.write_text('Synthetic timing illustration only. No instrument or amplifier connected.\n')
        source=model.bias_source.read(data,info)
        stamp=lambda path:sha256(path.read_bytes()).hexdigest()
        record=dict(capture_sha256=stamp(data),metadata_sha256=stamp(info),trace_sha256=stamp(trace),
           trace_span_ns=[0,440000000],source_zero_ns=0,clock_error_ns=500,
           basis='Synthetic control. Source and trace clocks aligned at zero. Endpoints include channel error.',
           synchronized=True,intact=True,markers_ns=dict(request=[300000000,300004000],
              preamp_off=[300147000,300151000],screen_on=[301950000,301970000],
              primary_start=[320050000,320054000],primary_end=[320060000,320064000]))
        markers.write_text(json.dumps(record))
        q=model.read(data,info,trace,markers)
        assert q['source_relation']=='inside source range' and not q['prediction_after_last_sample']
        assert [q['earliest_prediction_ns'],q['bound_prediction_ns']]==[200249500,400250500]
        t=q['timing']
        assert t['preamp_off']['delay_ns']==[143000,151000]
        assert t['screen_on']['delay_ns']==[1946000,1970000]
        assert t['primary_start']['delay_ns']==[20046000,20054000]
        assert t['primary_travel']['delay_ns']==[6000,14000]
        assert [r['comparison'] for r in t.values()]==['limit unresolved','inside model interval','late','limit unresolved']
        assert not any(q[x] for x in ['release','hardware_verified','operation_authorized'])
        states=[]
        for pair,status in [(None,'missing'),([2,3],'before source prediction'),
              ([410000000,410100000],'after source prediction'),([200249000,200250000],'overlaps source range')]:
            temp=deepcopy(record)
            temp['markers_ns']['request']=pair
            doc=model.align(source,temp,stamp(trace))
            assert doc['source_relation']==status
            if pair is None:
                assert all(doc['timing'][x]['comparison']=='missing' for x in model.BUDGETS)
                assert doc['timing']['primary_travel']==q['timing']['primary_travel']
            states.append(status)
        for rise,expected in [(0,'no predicted request in source record'),(1200000,'no forced crossing')]:
            data.write_text(test_source.sample(rise)[1])
            modified=dict(record,capture_sha256=stamp(data))
            st=model.align(model.bias_source.read(data,info),modified,stamp(trace))
            assert st['source_relation']==expected
            states.append(expected)
        data.write_text(src)
        cases=[('synchronized',False),('intact',1),('trace_sha256','x'),('capture_sha256','x'),
               ('metadata_sha256','x'),('clock_error_ns',-1),('clock_error_ns',True),('source_zero_ns',.1),
               ('basis','unknown'),('trace_span_ns',[1,1]),('trace_span_ns',[1,2]),
               ('trace_span_ns',[500000000,501000000]),('markers_ns',[])]
        bad=[dict(record,**{k:v}) for k,v in cases]+[dict(record,release=True)]
        for x in ([5,1],[1,2,3],[0,False],[1.1,1.2],[-1,2],[1,440000001],'missing'):
            obj=deepcopy(record)
            obj['markers_ns']['primary_start']=x
            bad.append(obj)
        for item in bad:
            try:model.align(source,item,stamp(trace))
            except ValueError:continue
            raise AssertionError(item)
        failures=0
        for file in (data,info,trace,markers):
            base=file.read_bytes()
            file.write_bytes((base+b' ' if file!=markers else b'{"intact":true,"intact":false}'))
            try:model.read(data,info,trace,markers)
            except ValueError:failures+=1
            else:raise AssertionError(file.name)
            finally:file.write_bytes(base)
        assert failures==4
        return dict(release=False,hardware_verified=False,synthetic=True,example=record,comparison=q,
            other_states=states,invalid=len(bad)+failures,interval_pairs=controls(),
            hashes={f.name:stamp(f) for f in [Path(__file__),Path(model.__file__),Path(test_source.__file__),
              Path(model.bias_source.__file__),E/'source-comparison.json',E/'grid-contact.json']},
            scope='Synthetic marker examples only. No hardware or power clearance.')


if __name__=='__main__':
    assert __debug__ and sys.argv[1:] in (['--write'],['--check'])
    v=check()
    f=E/'action-timing.json'
    s=json.dumps(v,indent=1,allow_nan=False)+'\n'
    if sys.argv[1]=='--write':f.write_text(s)
    assert f.read_text()==s
    print(v['interval_pairs'],v['invalid'],len(v['other_states']))
