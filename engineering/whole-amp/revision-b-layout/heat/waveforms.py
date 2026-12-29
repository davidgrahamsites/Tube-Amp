"""Replay warm Revision B circuit inputs. Save terminal statistics, never the vendor model."""
from pathlib import Path
import re
import sys
from unittest.mock import patch

import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'capture'))
from paths import E,R,read,dump,sha
sys.path.insert(0,str(R/'power'))
import filter_level as f
import rating_source as src

SP=f.p.rated.sp
SUFFIX={'k':1.e3,'meg':1.e6,'g':1.e9,'gig':1.e9,'t':1.e12,'m':1.e-3,'u':1.e-6,'n':1.e-9,'p':1.e-12,'':1.}


def number(x):
    a=re.fullmatch(r'([\d.]+(?:[Ee][+-]?\d+)?)([A-Za-z]*)',x)
    assert a,x
    return float(a[1])*SUFFIX[a[2].lower()]


def circuit(path,line,steps):
    if line==220:
        b,_,seed,drive,ident=f.reference()
        with patch.dict(f.c.OPTIONS,{f.v.KEY:f.g.model.VERSIONS['C']}),patch.object(f.c,'NET',f.g.model.trial_input):
            base=f.v.model(path,line,f.v.KEY)
        reference=f.E/'filter-level-220-128.json'
        ref=f.read(reference)['run']
        assert f.digest(base,b['drive_mVpk'],seed)==ident['sha256']['filter']
    else:
        assert line in (108,120,132,198,235.4,242)
        base,_=src.model_at(path,line)
        src.check_base(base)
        reference=f.E/f'combined-offCguard-{line}.json'
        ref=f.read(reference)['runs'][-1]
        seed=ref['initial_slow_nodes_V']
        drive=ref['input_mVpk']
    deck=src.driven(base,drive,seed)
    key=f.p.fixture_hash(deck)
    assert key==ref['applied_deck_sha256']
    return deck,dict(line_V=line,steps=steps,fixture=key,reference=reference.name,
         reference_hash=sha(reference),reference_W=ref['last_four_100ms'][-1]['power_W'],
         filter_feedback_pF=1470 if line==220 else 1500,drive_mVpk=drive)


def cards(deck):
    depth=0
    for l in deck.splitlines()[1:]:
        line=l.strip()
        if line.lower().startswith('.subckt'):
            depth+=1
        elif line.lower().startswith('.ends'):
            depth-=1
        elif depth==0 and line and line[0].lower() in 'rcd':
            k,a,b,v=line.split()
            yield k,(a.lower(),b.lower(),v)
    assert depth==0


def probes(parts):
    nodes=set('pass_heat screen_limited fallback_ma preamp_v cb506_rect cb506_stage speaker envelope five_i2 pA_w pB_w ot_pa ot_pb k_a k_b el34_sa el34_sb raw5 post_cut'.lower().split())
    extra=set()
    for k,(a,b,v) in parts.items():
        nodes.update([a,b])
        if k[0].upper()=='D':extra.add('@'+k.lower()+'[id]')
        if k[0].upper()=='C':extra.add('@'+k.lower()+'[i]')
    return sorted('v('+k+')' for k in nodes-{'0'})+sorted(extra)


def simulate(deck,names,end,steps):
    SP.load(deck)
    try:
        SP.cmd("option itl4=300")
        for i in range(0,len(names),25):
            SP.cmd("save "+" ".join(names[i:i+25]))
        dt=1/(steps*1000)
        t0=max(0,end-.202)
        SP.cmd(f"tran {dt:.15g} {end:.12g} {t0:.12g} {dt:.15g}")
        t=np.asarray(SP.vector("time")).copy()
        assert len(t) and abs(t[-1]-end)<1.e-9 and np.all(np.diff(t)>0),SP.logs[-12:]
        waves={}
        for k in names:
            try:
                a=np.asarray(SP.vector(k)).copy()
                assert a.shape==t.shape and np.isfinite(a).all(),(k,a.shape,t.shape)
            except Exception as exc:
                raise RuntimeError((k,SP.logs[-10:])) from exc
            waves[k]=a
        return t,waves
    finally:
        SP.cmd('destroy all')
        SP.cmd('remcirc')


def derive(x,mean,rms,get,result):
    # Keep plate and grid currents distinct. Use both sides of each power element.
    q={}
    def pair(a,b):return get(a)-get(b)
    def winding(a,r,c):
        t,b,v=result[r]['nodes'][0],result[r]['nodes'][1],number(result[r]['value'])
        i=pair(t,b)/v
        return mean(i*pair(a,c))
    for label,ref,plate,cathode in [
            ('V1a','R4','cl_p1','cl_k1'),('V1b','R7','cl_p2','cl_k2'),
            ('V2a','R12','dr_p1','dr_k1'),('V2b','R15','dr_p2','dr_k2'),
            ('V3a','R21','dr_p3','dr_k3'),('V3b','R22','b_pre','dr_cf'),
            ('V4a','R29','pi_p1','pi_k'),('V4b','R30','pi_p2','pi_k')]:
        q[label+'_apparent_W']=winding(plate,ref,cathode)
    for n,i in [('a',5),('b',6)]:
        r=result['RP'+n.upper()]
        j=pair('p'+n+'_w','ot_p'+n)/number(r['value'])
        s=pair('screen_limited','el34_s'+n)/1874.
        q[f'V{i}_plate_W']=mean(j*pair('ot_p'+n,'k_'+n))
        q[f'V{i}_screen_feed_W']=mean(s*pair('el34_s'+n,'k_'+n))
    q['monitor_old_W']=mean(get('b_screen')*np.maximum(0,get('b_screen')-8)/76950.)
    q['monitor_fallback_W']=mean(get('b_screen')*get('fallback_ma')*.001)
    q['prior_preamp_pass_W']=mean(pair('post_cut','b_pre')*get('cb506_stage'))
    q['heater_leakage_W']=.00252*mean(get('raw5'))
    q['preamp_grid_body_V']=rms(get('bias_grid'))
    return q


def interval(t,w,parts,end,width):
    # Interpolate only the two edges. Weight each adaptive time step by its duration.
    x=np.r_[end-width,t[(t>end-width)&(t<end)],end]
    assert t[0]<=x[0]+1.e-12 and t[-1]+1.e-12>=x[-1]
    dt=np.diff(x)
    weights=.5*np.r_[dt[0],dt[:-1]+dt[1:],dt[-1]]/width
    assert abs(sum(weights)-1)<1.e-8 and min(weights)>0
    def mean(a):return float(np.sum(weights*a))
    def rms(a):return float(np.sqrt(max(0,mean(a*a))))
    w={k:np.interp(x,t,v) for k,v in w.items()}
    w['v(0)']=np.zeros(len(x))
    def node(k):return w['v('+k+')']
    table={}
    for k,(a,b,v) in parts.items():
        u=node(a)-node(b)
        p=k[0].upper()
        if p=='R':i=u/number(v)
        elif p=='D':i=w['@'+k.lower()+'[id]']
        else:i=w['@'+k.lower()+'[i]']
        row=dict(nodes=[a,b],value=v,mean_V=mean(u),rms_V=rms(u),mean_A=mean(i),
                 rms_A=rms(i),peak_A=float(np.amax(np.abs(i))))
        if p!='C':row['mean_W']=mean(u*i)
        else:row['energy_drift_W']=mean(u*i)
        table[k]=row
    speaker=node('speaker')
    fund=2*abs(np.sum(weights*speaker*np.exp(-2j*np.pi*1000*x)))
    values={k:dict(mean=mean(node(k)),rms=rms(node(k))) for k in
          'pass_heat fallback_ma cb506_rect cb506_stage five_i2 b_pre b_early b_main b_screen bias_out href screen_limited'.split()}
    return dict(end_s=end,span_s=width,samples=len(x),max_step_us=float(max(dt)*1.e6),cards=table,
           derived=derive(x,mean,rms,node,table),fundamental_W=float(fund**2/16),speaker_W=mean(speaker**2)/8,nodes=values)


def run(path,line,steps,end):
    deck,row=circuit(path,line,steps)
    parts=dict(cards(deck))
    names=probes(parts)
    print('waveforms.py',line,steps,end,len(parts),len(names),row['fixture'],flush=True)
    for k,(a,b,v) in parts.items():
        if k[0]=='R':assert number(v)>0
    digest=sha(Path(__file__))
    cache=path/f'heat-raw-{line}-{steps}-{end}-{row["fixture"][:12]}.npz'
    if cache.exists():
        with np.load(cache) as src:
            t=src['t']
            w={k:src[k] for k in names}
    else:
        t,w=simulate(deck,names,end,steps)
        if end>.3:np.savez(cache,t=t,**w)
    if end<.3:
        probe=interval(t,w,parts,end,end/2)
        print('check',probe['derived']['V5_plate_W'],len(probe['cards']))
        print('probe',t[0],t[-1],len(t),max(w['@d3[id]']),max(w['@c29[i]']),flush=True)
        return
    windows=[interval(t,w,parts,stop,.100) for stop in [end-.1,end]]
    gap=abs(windows[-1]['fundamental_W']-row['reference_W'])
    assert max(a['max_step_us'] for a in windows)<=1000.01/steps
    assert all(a['cards']['C29']['rms_A']>.005 and a['cards']['D3']['mean_W']>.001 for a in windows)
    print('power',row['reference_W'],[a['fundamental_W'] for a in windows],gap,flush=True)
    assert gap<.1,gap
    row.update(hardware_verified=False,release=False,windows=windows,steps_delta_W=gap,reader_hash=digest)
    dump(E/f'loss-waves-{line}-{steps}.json',row)
    cache.unlink(missing_ok=True)


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(),float(sys.argv[2]) if '.' in sys.argv[2] else int(sys.argv[2]),
        int(sys.argv[3]),float(sys.argv[4]))
