"""Keep failed switching traces separate from completed responses. Recover the fixture from the accepted analog record."""
from pathlib import Path
import sys,json,re,math,importlib,hashlib
HERE=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def capture(work,rev,params,log):
    assert rev in ('e','f')
    module=HERE.parents[1]/('revision-'+rev)/'analysis'
    sys.path.insert(0,str(module))
    driver=importlib.import_module('continuous_'+rev)
    job,_,out,_=driver.prepare(work,*driver.parse(params))
    assert not out.exists()
    raw=log.read_text().splitlines()
    unique=lambda pattern:next_item(pattern,raw)
    name,stop,step=unique(r'pulse_trace.py start (\S+) (\S+) (\S+)')
    assert name==job['tag']and float(step)==job['ns']*1e-9 and float(stop)==job['cycles']/20000
    count,when,elapsed=unique(r'pulse_trace.py returned (\d+) \[([0-9.e+-]+)\] (\S+) seconds')
    assert 0.<float(when)<float(stop)and int(count)>0
    failure,=unique(r'(stderr doAnalyses: TRAN: .*Timestep too small.*)')
    assert 'stderr tran simulation(s) aborted'in raw and raw[-1]=='ArithmeticError: No valid end window'
    bad=float(re.search(r'time = (\S+),',failure).group(1))
    assert math.isclose(bad,float(when),rel_tol=1e-5)
    return dict(revision=rev.upper(),run=name,fixture=job['fixture'],driver=job['code'],source=job['analog']['raw'],
        log_sha256=sha(log),recorder=sha(Path(__file__)),stop_target_s=float(stop),max_step_s=float(step),
        returned_samples=int(count),last_time_s=float(when),cycles_reached=math.floor(float(when)*20000),
        cycles_required=job['cycles'],message=failure,exception=raw[-1],final_window=None,
        output_voltage_V=None,hardware_verified=False,release=False,operation_authorized=False)


def next_item(pattern,raw):
    row,=[m.groups() for line in raw if (m:=re.fullmatch(pattern,line))]
    return row


if __name__=='__main__':
    assert __debug__
    rev,params=sys.argv[2:4]
    doc=capture(Path(sys.argv[1]),rev,params,Path(sys.argv[4]))
    target=HERE.parents[1]/('revision-'+rev)/'analysis/evidence'/(doc['run']+'-stopped.json')
    if not target.exists()and '--check'not in sys.argv:
        target.write_text(json.dumps(doc,allow_nan=False,indent=1)+'\n')
    assert json.loads(target.read_bytes())==doc
    print('stopped.py',rev,doc['run'],doc['cycles_reached'],doc['final_window'])
