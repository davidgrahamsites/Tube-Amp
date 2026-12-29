"""Check split calculations against a single circuit. Keep failed DC solutions visible."""
from hashlib import sha256
from pathlib import Path
import sys
import json
import re
import numpy as np
import j1_source as j1
from j1_source import sf,TRIAL,direct,sp,check,frontend,p,FREQ,AMP,fit
import cutoff


def assembled(folder,line,tap,cap,presence,name):
    par=sf.front(100000,47000,100.)
    q=dict(line_V=float(line),tap=tap,pF=cap,presence=presence,load='rated',theta=TRIAL)
    d,rx=direct.physical(folder,line,par,q)
    if name!='rated':
        assert tap==8
        d=check.speaker(d,check.MODELS[name],2.)
        key='Rvoice SPEAKER '
        assert d.count('Ccable speaker 0 2.0n')==1
        d=d.replace('Ccable speaker 0 2.0n','Cspeaker_cable speaker 0 2.0n')
    else:key=f'RLOAD SPEAKER 0 {tap}'
    assert d.count(key)==1,key
    # Monitor current into the driver only. Cable shunt current stays on the speaker side.
    d=d.replace(key,'Vout_test SPEAKER coil_top 0\n'+key.replace('SPEAKER','coil_top'))
    a='Vdry test_in 0 DC 0 AC 1\nVdrive test_in low 0'
    rc='\n'.join(rx.splitlines()[2:-1])
    assert rc.count(a)==1 and d.count('Idry 0 MIX_OUT DC 0 AC 1')==1
    inputs=frontend(folder,line)
    assert inputs.count('R1 INPUT INPUT_STOP 68000.0')==1
    inputs=inputs.replace('R1 INPUT INPUT_STOP 68000.0',
              'Vjack_test INPUT jack_inside 0\nR1 jack_inside INPUT_STOP 68000.0')
    d=d.replace('Idry 0 MIX_OUT DC 0 AC 1',rc.replace(a,'Vsource PICKUP 0 DC 0 AC 1\n'+inputs))
    assert 'Vdrive test_in' not in d and d.count('R31 OT_4 NFB_NODE 100000')==1
    assert d.count('Xloop_U901_0')==1 and d.count('Vpos pos15')==1
    assert d.count('CblockA CL_P1 grade_half 220n')==1
    assert d.count("CCABLE INPUT 0 470p")==1
    assert d.lower().count("cspeaker_cable ")==int(name!="rated")
    return d


def small_seed(deck):
    sp.logs.clear()
    sp.load(deck)
    sp.cmd('op')
    assert any('No. of Data Rows : 1' in l for l in sp.logs),sp.logs[-4:]
    sp.logs.clear()
    sp.cmd('display')
    a=[l for l in sp.logs if 'voltage' in l.lower()]
    assert len(a)>5,sp.logs[:12]
    nodes=[]
    for l in a:
        m=re.match(r'^stdout\s+(\S+)\s+:\s+voltage',l,re.I)
        if m:
            k=m.group(1)
            if k.startswith('v('):k=k[2:-1]
            if re.match('^[a-z0-9_.$:]+$',k,re.I):nodes.append(k)
    assert len(nodes)>5,a[:4]
    v={n:float(sp.vector('v('+n+')')[-1]) for n in nodes}
    sp.cmd('destroy all')
    sp.cmd('remcirc')
    return v

def seeds(folder,line,tap,cap):
    load,rx=direct.physical(folder,line,sf.front(100000,47000,100.),dict(line_V=float(line),tap=tap,pF=cap,presence=.5,load='rated',theta=TRIAL))
    records=[small_seed(x) for x in (j1.front_only(folder,line),direct.ac.append_elements(rx,['Rprobe_term mix_out 0 10meg','Cprobe_term mix_out 0 1e-18']),load)]
    z={k:v for dc in records for k,v in dc.items() if k!='test_in'}
    z['low']=records[0]['low']
    z['mix_out']=records[1]['mix_out']
    z['jack_inside']=z['input']
    z['coil_top']=0.
    return z

def seeded(d,z,external=False):
    active=re.sub(r'(?mi)^\.nodeset .*$', '',d)
    cards=[f'.nodeset v({k})={v:.14g}' for k,v in sorted(z.items()) if not (external and '.' in k)]
    return direct.ac.append_elements(active,cards)


def move(d,mode):
    i=d.index('R24 MIX_OUT ')
    j=d.index('C601 FX_RETURN')
    k=d.index('CFB OT_4')
    assert i<j<k
    tail,front=d[i:j],d[j:k]
    if mode=='output_first':return d
    if mode=='receiver_first':
        body=front+tail
    else:
        a=front.index('Vsource PICKUP ')
        b=front.index('Vpos pos15 ')
        r=front[:a]+front[b:]
        f=front[a:b]
        body={'source_first':f+r+tail,'source_last':r+tail+f,
              'receiver_last':f+tail+r,'start_return':r+f+tail}[mode]
    result=d[:i]+body+d[k:]
    assert sorted(result.splitlines())==sorted(d.splitlines())
    return result


NAMES=('pickup','input','low','speaker','ot_4','eqmid','external_send','b_early','cl_p1','b_pre',
       'mix_out','eq2_out','k_a','k_b','fx_return','b_main','bias_grid')+cutoff.INNER


def solve(d,ppd):
    sp.logs.clear()
    sp.load(d)
    issue=[s for s in sp.logs if re.search('Error on line|circuit not parsed|device already exists|fatal error',s,re.I)]
    if issue:raise ValueError(sp.logs[-9:])
    # An OP sweep must complete without a substitute transient trajectory.
    sp.cmd('optran 1 1 1 0 0 0')
    sp.cmd('option itl1=500')
    diag={}
    try:
        sp.cmd('op')
        diag.update(warnings=[s[:145].strip() for s in sp.logs if
            re.search('aborted|unknown node|too many iterations|Error:|failed|singular',s,re.I)][-8:])
        if not any('No. of Data Rows : 1' in l for l in sp.logs):
            return None,dict(diag,stage='dc_failed')
        dc={k:float(sp.vector(f'v({k})')[-1]) for k in NAMES}
        assert all(np.isfinite(x) for x in dc.values())
        assert 7.45<dc['eqmid']<7.55 and 190<dc['b_early']<dc['b_pre']
        checkoff=cutoff.verify({k:np.array([v]) for k,v in dc.items()})
        sp.cmd(f'ac dec {ppd} 20 20000')
        if not any(f'No. of Data Rows : {ppd*3+1}' in l for l in sp.logs):
            return None,dict(diag,stage='ac_failed',trace=sp.logs[-4:])
        f=np.real(sp.vector('frequency')).copy()
        w={n:np.array(sp.vector(f'v({n})')) for n in NAMES}
        w.update({n:np.array(sp.vector(f'i({n})')) for n in ('vjack_test','vout_test')})
        assert len(f)==3*ppd+1 and np.all(np.isfinite(f)) and np.all(np.diff(f)>0)
        assert all(np.isfinite(v).all() and len(v)==len(f) for v in w.values())
        assert np.max(abs(w['pickup']-1.))<1.e-6 and np.min(np.real(w['input']/w['vjack_test']))>0
        return (f,w,dc,checkoff),dict(diag,stage='solved')
    finally:
        sp.cmd('destroy all')
        sp.cmd('remcirc')


def measure(raw,source,reported):
    f,w,dc,checkoff=raw
    voltage=w['speaker']/w['input']
    current=w['vout_test']/w['input']
    active=np.real(voltage*np.conj(current))
    assert min(active)>0.
    tag=reported['load']
    z=reported['tap'] if tag=='rated' else fit.impedance(2j*np.pi*f,check.MODELS[tag])
    ratio_error=float(max(abs(voltage/current/z-1)))
    assert ratio_error<3.e-4
    def read(u):
        return (AMP*10.**(j1.db(f,u)/20.)).tolist()
    mW=1.e3*AMP**2*10.**(j1.db(f,active)/20.)
    low=j1.db(f,w['low']/w['input'])
    errors={'low_dB':float(max(abs(low-source['low_from_jack_dB']))),
            'power_dB':float(max(abs(10.*np.log10(mW/np.asarray(reported['mW'])))))}
    signals={k:read(w[n]/w['input']) for k,n in
          [('measured_Vrms','speaker'),('rms_A','vout_test'),('fixed_Vrms','ot_4')]}
    for key,v in signals.items():
        errors[key+'_dB']=float(max(abs(20.*np.log10(np.array(v)/reported[key]))))
    errors['source_to_jack_dB']=float(max(abs(j1.db(f,w['input'])-source['source_to_jack_dB'])))
    return dict(dc=dc,channel=checkoff,ratio_error=ratio_error,delta=errors,mW=mW.tolist(),
        low_dB=low.tolist(),**signals,agrees=max(errors.values())<.01)


def main(folder,limit):
    source=j1.E/'j1-source.json'
    output=j1.E/'j1-power.json'
    inp=json.loads(source.read_text())
    base=json.loads(output.read_text())
    assert inp['frequency_Hz']==base['frequency_Hz']==FREQ.tolist()
    assert base['hashes'][source.name]==sha256(source.read_bytes()).hexdigest()
    # Reproduce the rejected first draft. Case-insensitive component names collided.
    broken=assembled(folder,'220',8,75,.5,'nominal').replace('Cspeaker_cable speaker','Ccable speaker')
    sp.logs.clear()
    sp.load(broken)
    parser_test=[l for l in sp.logs if 'device already exists' in l.lower()]
    assert parser_test,sp.logs[-6:]
    sp.cmd('remcirc')
    origin=[source,output]+[Path(m.__file__) for m in (j1,direct,check,cutoff,direct.ac,sf,fit,p,sp)]+[Path(__file__)]
    hashes={x.name:sha256(x.read_bytes()).hexdigest() for x in origin}
    ppd=480
    rows=[]
    controls=[]
    keyed={}
    for ref in inp['rows']:
        line=ref['line']
        ordered=sorted([r for r in base['rows'] if r['line']==line],
               key=lambda q:(q['tap']!=8,q['load']!='rated'))
        assert len(ordered)==6
        for target in ordered:
            n=target['load']
            t,c=target['tap'],target['pF']
            if (line,t) not in keyed:
                keyed[line,t]=seeds(folder,line,t,c)
            seed=keyed[line,t]
            d=assembled(folder,line,t,c,.5,n)
            spec=dict(line=line,tap=t,coil=n,pF=c,hash=p.fixture_hash(d),points=ppd,
                seeds=len(seed),seed_hash=sha256(json.dumps(seed,sort_keys=True).encode()).hexdigest())
            if not rows:
                for mode,kind in [('output_first','all'),('output_first','external'),('receiver_first','none')]:
                    q=move(d,mode)
                    if kind!='none':
                        q=seeded(q,seed,kind=='external')
                    op,h=solve(q,120)
                    controls.append(dict(mode=mode,initial=kind,**h))
                    print('control',mode,kind,h['stage'],flush=True)
            attempts=[]
            answer={}
            for mode in ['receiver_first','source_first','source_last','receiver_last','start_return','output_first']:
                deck=seeded(move(d,mode),seed)
                raw,h=solve(deck,ppd)
                attempts.append(dict(mode=mode,hash=p.fixture_hash(deck),**h))
                print('joint',line,t,n,mode,h['stage'],flush=True)
                if raw:
                    answer=measure(raw,ref,target)
                    print('compare',max(answer['delta'].values()),flush=True)
                    break
            rows.append(dict(spec=spec,attempts=attempts,**answer))
            if limit and len(rows)>=limit:break
        if limit and len(rows)>=limit:break
    receipt=dict(rows=rows,controls=controls,rejected_duplicate_cable=parser_test,hashes=hashes,hardware_verified=False,release=False,
        frequency_Hz=FREQ.tolist(),input_rms_V=AMP,threshold_dB=.01,
        scope='Same linearized models and fixed supplies. Reorder whole sections. Keep every component. Use unconstrained DC starting estimates only. Retain every failed solve.')
    if limit:
        (folder/'j1-preview.json').write_text(json.dumps(receipt,allow_nan=False))
    else:
        assert len(rows)==42
        (j1.E/'j1-compare.json').write_text(json.dumps(receipt,indent=1,allow_nan=False)+'\n')
    print('compare',len(rows),sum(r.get('agrees',False) for r in rows),flush=True)


if __name__=='__main__':main(Path(sys.argv[1]),int(sys.argv[2]) if len(sys.argv)>2 else 0)
