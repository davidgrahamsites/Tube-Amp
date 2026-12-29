"""Bound component and lead variation on the fixed tap. Recalculate DC for each resistive change."""
from pathlib import Path
from itertools import product
from hashlib import sha256
import sys
import json
import numpy as np
import response as r

bank=r.b
PORT=r.pr
p=r.p
LINES=['108','120','132','198','220','235.4','242']
PPD=120


def front(a,b,c):
    return dict(R31_ohm=a,R32_ohm=b,C21_nF=c)


def base(d,v,*,physical=False):
    active=[]
    for line in d.splitlines():
        cols=line.split()
        if line.startswith('R31 '):
            assert cols==['R31','OT_4','NFB_NODE','100000.0']
            # basis() inserts Vprobe and rewrites R31. Add this current only on its receiving side.
            if physical:
                line=f'R31 OT_4 NFB_NODE {v["R31_ohm"]}'
            else:
                difference=1./v['R31_ohm']-1./100000.
                line+=f'\nGdelta rx_fb NFB_NODE rx_fb NFB_NODE {difference:.16g}'
            active.append('R31')
        elif line.startswith('R32 '):
            assert cols[1:3]==['NFB_NODE','0'] and float(cols[3])==47000
            line=f'R32 NFB_NODE 0 {v["R32_ohm"]}'
            active.append('R32')
        elif line.startswith('C21 '):
            assert cols[1:3]==['NFB_NODE','PRES_TOP']
            line=f'C21 NFB_NODE PRES_TOP {v["C21_nF"]}n'
            active.append('C21')
        yield line
    assert set(active)=={'C21','R31','R32'}


def operating(d,v,*,physical=False):
    return '\n'.join(base(d,v,physical=physical))+'\n'


def bounds(tag):
    dc=list(product((94000,106000),(47940,46060),(110,90)))
    # Measured units must stay within these electrical limits, including drift and uncertainty.
    limits=[(253.8,289.2),(20.68,25.32),(11760.,12240.),(.8,1.2),(4.23,5.17),(1980.,2420.),(0.,1000.)]
    if tag in ('tight','damper'):
        if tag=='damper':limits[4]=(4.465,4.935)
        dc=list(product((98500,101500),(47940,46060),(110,90)))
    elif tag!='wide':raise ValueError(tag)
    return list(map(lambda v:front(*v),dc)),limits


def adjusted(h,j,v,limits):
    old=max(1.,25000*(1.-v))
    for pi,fb in product(*limits[:2]):
        head=PORT.components(h,j,pi,fb)
        for series,k in product(*limits[2:4]):
            pot=max(1.,25000*k*(1.-v))
            trial=PORT.change(head,1,1./(series+pot)-1./old)
            for rr,cc,ll in product(*limits[4:]):
                z=rr+j*ll*1.e-9+1./(j*cc*1.e-9)
                current=PORT.change(trial,4,1./z)
                yield (pi,fb,series,k,rr,cc,ll),PORT.read(current)


def test(q,result,f):
    T,out,fx=result
    a=r.metric(f,T,out,fx)
    margin=abs(T+1.)
    ix=np.argmin(margin)
    a['d_min']=float(margin[ix])
    a['d_Hz']=float(f[ix])
    a['hazard']=int(np.count_nonzero((T[:-1].real<-1)&(T[1:].real<-1)&(T[:-1].imag*T[1:].imag<0)))
    return dict(theta=q,**a)


def screen(folder,line,tag,index,ppd=PPD):
    opts,limits=bounds(tag)
    v=opts[index]
    point=bank.read(folder,line)
    source,copper=p.source(folder,point)
    circuits=p.options(source,copper,True)
    decks=[operating(d,v) for w,d,err in circuits]
    key=sha256(Path(__file__).read_bytes()+Path(r.__file__).read_bytes()+json.dumps([bank.key(d,ppd) for d in decks]).encode()).hexdigest()
    save=folder/f'expanded-{tag}-{line}-{index}-{ppd}.json'
    if save.exists() and json.loads(save.read_text())['key']==key:
        print('verified previous input',save.name,flush=True)
        return
    rows=[]
    dc=[]
    for (w,d,err),deck in zip(circuits,decks):
        tap=w['tap']
        f,z,bias,diff=bank.get(folder,deck,ppd,create=True)
        j=2j*np.pi*f
        dc.append(dict(tap=tap,pF=round(w['cap_pF']),bias=bias,dc_delta_V=diff,winding=err))
        for knob,load in product(r.KNOBS,p.loads(tap)):
            h=PORT.load_ports(z,j,tap,knob,load)
            conf=dict(line_V=point['line_V'],tap=tap,pF=round(w['cap_pF']),presence=knob,load=load)
            for q,result in adjusted(h,j,knob,limits):
                rows.append(dict(**conf,**test(q,result,f)))
        print(line,tag,index,tap,round(w['cap_pF']),len(rows),flush=True)
    assert len(rows)==162*128
    stats=r.summary(rows)
    fails=[q for q in rows if not q['passed']]
    critical={k:sorted((u for u in rows if u[k] is not None),key=lambda u:u[k],reverse=rev)[:3] for k,rev in
        [('gm_dB',False),('pm_deg',False),('peak_dB',True),('d_min',False),('from_return_peak_dB',True)]}
    result=dict(line_V=point['line_V'],input=point,key=key,grid=ppd,base=v,dc=dc,score=stats,
        groups=[dict(L_nH=L,score=r.summary([q for q in rows if q['theta'][6]==L])) for L in limits[-1]],
        critical=critical,danger=sum(q['hazard'] for q in rows),first_failures=fails[:6],limits=limits)
    save.write_text(json.dumps(result,allow_nan=False))
    print('full',line,tag,index,stats['passed'],stats['peak'],stats['angle'],stats['margin'],flush=True)


if __name__=='__main__':
    import subprocess
    scratch,group=Path(sys.argv[1]),sys.argv[2]
    jobs=[]
    for item in sys.argv[3:]:
        line,_,choice=item.partition(':')
        assert line in LINES
        for i in ([int(x) for x in choice.split(',')] if choice else range(8)):
            assert 0<=i<8
            jobs.append((line,i))
    if len(jobs)==1:
        line,i=jobs[0]
        screen(scratch,line,group,i)
    else:
        if not jobs:raise ValueError('Select at least one line voltage.')
        # Do not let the libngspice state from one transfer fit affect the next point.
        for line,index in jobs:
            subprocess.run([sys.executable,'-B',str(Path(__file__)),str(scratch),group,
                line+':'+str(index)],check=True)
