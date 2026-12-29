"""Check sensitivity of the linearized wet gain to the operating-point calculation."""
from pathlib import Path
from hashlib import sha256
from platform import machine
import json
import sys
import numpy as np
from wet_tone import seed,SP,E,read,sha,fixture,OPTS

NODES=('out','io','be','bo','bbas','abc','plus','minus','acin','db','dref','ref')
SRC=E/'loss-wet.json'


def name(q,method,step,stop,channel,closed):
    return '-'.join(str(x)for x in (f"{q['command_V']:g}",method,step,stop,channel,int(closed)))


def one(q,method,step,stop,channel,closed):
    d=fixture(q)
    if channel!='source':
        v,=[r for r in d.splitlines()if r.startswith('Vport ')]
        assert v.endswith(' AC 1')
        d=d.replace(v,v[:-1]+'0')
        if channel=='test':
            assert d.count('Itest 0 out DC 0 AC 0')==1 and not closed
            d=d.replace('Itest 0 out DC 0 AC 0','Itest 0 out DC 0 AC 1')
        else:
            assert channel=='command'
            line,=[r for r in d.splitlines()if r.startswith('VCTRL ')]
            d=d.replace(line,line+' AC 1')
    if closed:
        assert d.count('RLOAD out 0 110k')==1
        d=d.replace('RLOAD out 0 110k','RLOAD out 0 10000.1')
    assert method in ('initial','direct','tight','settle')
    opt=OPTS.replace('.options','option')
    if method=='tight':
        opt=opt.replace('reltol=.0001','reltol=1e-6').replace('abstol=1e-12','abstol=1e-14').replace('vntol=1e-7','vntol=1e-9')
    if method=='direct':
        seeds=seed.guess(q['command_V'])
        line,=[r for r in d.splitlines()if r.startswith('.nodeset')]
        d=d.replace(line,'.nodeset v(io)=0 '+' '.join(f'v({n})={x:.13g}' for n,x in seeds.items()))
    tran='optran 1 1 1 100n 0 0' if method=='direct'else f'optran 0 0 0 {step}n {stop}u 0'
    SP.logs.clear()
    SP.load(d)
    def getop():
        z={k:float(SP.vector('v('+k+')')[-1])for k in NODES}
        z['control_A']=float(SP.vector('i(v.xota.v3)')[-1])
        z['balance_A']=(5-z['be'])/1.e4+(z['bo']-z['be'])/1.e5+(z['bo']-z['bbas'])/1.e3-(z['abc']+15)/1.e6-z['control_A']
        return z
    try:
        SP.cmd(opt)
        SP.cmd(tran)
        SP.cmd('op')
        if not len(SP.vector('v(out)')):raise ArithmeticError('no operating point')
        before=getop()
        SP.cmd('ac lin 1000 20 20000')
        axis=np.asarray(SP.vector('frequency')).real
        if len(axis)!=1000:raise ArithmeticError('incomplete AC sweep')
        assert np.allclose(axis,np.arange(20,20020,20),rtol=0,atol=1.e-7)
        ports=np.array([SP.vector('v('+k+')') for k in ('out','io','bo','be')])
        assert ports.shape==(4,1000) and np.isfinite(ports).all()
        value=ports[0,49]
    finally:
        SP.cmd('destroy all')
        SP.cmd('remcirc')
    info=dict(arch=machine(),target=q['command_V'],port=channel,closed=closed,option=opt,
       optran=tran,method=method,step_ns=step,stop_us=stop,bias=before,gain_1k=float(abs(value)),
       initial_error=float(abs(value)-q['gain'])if channel=='source'and not closed else None,
       deck=sha256(d.encode()).hexdigest(),hardware_verified=False,release=False)
    return info,ports


def run(folder,jobs):
    stage=folder/('wet-start-'+sha(Path(__file__))[:8])
    stage.mkdir(exist_ok=True)
    points=read(SRC)['rows']
    deps=[Path(__file__),Path(__file__).with_name('wet_tone.py'),SRC,Path(seed.__file__),Path(seed.cal.__file__)]
    stamp={p.name:sha(p)for p in deps}
    for job in jobs:
        target,mode,step,times,group=job.split(':')
        q,=[r for r in points if r['command_V']==float(target)]
        for time in times.split(','):
            groupings=[('source',False),('source',True),('test',False),('command',False),('command',True)]
            count={'single':1,'audio':3,'both':5}[group]
            for channel,closed in groupings[:count]:
                args=(q,mode,int(step),int(time),channel,closed)
                key=name(*args)
                dest=stage/(machine()+'-'+key+'.npz')
                if dest.exists():
                    with np.load(dest) as f:assert json.loads(str(f['inputs']))==stamp
                    continue
                try:meta,h=one(*args)
                except ArithmeticError as why:
                    print('wet_bias.py',key,str(why),str(SP.logs[-10:])[-350:],flush=True)
                    dest.with_suffix('.json').write_text(json.dumps(dict(inputs=stamp,job=key,valid=False,reason=str(why),release=False,hardware_verified=False))+'\n')
                    continue
                temp=dest.with_suffix('.writing.npz')
                np.savez_compressed(temp,meta=json.dumps(meta),response=h,inputs=json.dumps(stamp))
                temp.replace(dest)
                z=meta['bias']
                print('wet_bias.py',key,meta['gain_1k'],z['control_A'],z['balance_A'],z['out'],flush=True)


if __name__=='__main__':run(Path(sys.argv[1]),sys.argv[2:])
