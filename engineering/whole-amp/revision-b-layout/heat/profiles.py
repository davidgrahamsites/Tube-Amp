"""Additional quiet, part-level and Drive-channel cases on the warm whole amplifier. Keep the source deck identity."""
from pathlib import Path
import sys
import numpy as np
import waveforms as w
from waveforms import E,sha,dump,read


def make(folder,line,step,mode):
    d,row=w.circuit(folder,line,step)
    source,=[k for k in d.splitlines() if k.startswith('Bsource PICKUP 0 V=')]
    assert source.endswith('*V(envelope)*sin(6283.185307179586*time)')
    nominal=float(source.split('=')[1].split('*')[0])
    assert abs(1000*nominal-row['drive_mVpk'])<1.e-8
    scale={'quiet':0.,'half':.5,'drive':1.,'clean':1.}[mode]
    # Replace only the source amplitude. Keep identical solution options and warm initial values.
    if scale!=1:
        amplitude=source.split('=')[1].split('*')[0]
        d=d.replace(source,source.replace('='+amplitude+'*',f'={scale*nominal:.15g}*'))
    if mode=='drive':
        for a,b in [('RK1A INPUT_STOP CL_IN .05','RK1A INPUT_STOP DR_IN .05'),
                    ('RK1B DR_G2 0 .05','RK1B CL_G2 0 .05')]:
            assert d.splitlines().count(a)==1
            d=d.replace(a,b)
        for n in range(4):
            card,=[k for k in d.splitlines() if k.startswith(f'Rk2_{n} ')]
            key,val=card.rsplit(' ',1)
            assert val==('1T' if n%2 else '.05')
            d=d.replace(card,key+(' .05' if n%2 else ' 1T'))
    row.update(profile=mode,parent_fixture=row['fixture'],fixture=w.f.p.fixture_hash(d),
               drive_mVpk=scale*row['drive_mVpk'],profile_hash=sha(Path(__file__)),reader_hash=sha(Path(w.__file__)))
    assert (mode=='clean')==(row['fixture']==row['parent_fixture'])
    return d,row


def extra(t,v,end):
    # Include the two non-linear cathode channels and the negative regulator shunt.
    x=np.r_[end-.1,t[(t>end-.1)&(t<end)],end]
    dt=np.diff(x)
    weight=5*np.r_[dt[0],dt[:-1]+dt[1:],dt[-1]]
    assert abs(sum(weight)-1)<1.e-9
    def node(k):return np.interp(x,t,v['v('+k+')'])
    def ave(q):return float(np.dot(weight,q))
    p={}
    for k in 'ab':
        drop=node('k_'+k)-node('sense_'+k)
        i=np.minimum(.125,np.maximum(0,.125/2.75*drop))
        p[k]=ave(drop*i)
        assert abs(p[k]-ave(node('power_'+k)))<2.e-6
    p['bias']=ave(node('z_ma')*(-.001*node('bias_filter')))
    p['upper']=ave(np.maximum(0.,node('b_screen')-node('screen_limited'))*node('b_screen'))/150000.
    assert min(p.values())>=-1.e-8
    return p


def run(folder,line,step,mode,end):
    deck,r=make(folder,line,step,mode)
    print('profiles.py',line,step,mode,r['drive_mVpk'],r['fixture'],end,flush=True)
    f=E/f'loss-{mode}-{line:g}-{step}.json'
    if f.exists() and end>=.8:
        prev=read(f)
        if all(prev[k]==value for k,value in r.items()) and prev['windows'][-1]['end_s']==end:
            print('verified prior inputs',f.name,flush=True)
            return
    parts=dict(w.cards(deck))
    names=sorted(set(w.probes(parts)+['v(power_a)','v(power_b)','v(z_ma)']))
    cache=folder/f'heat-aux-{r["fixture"][:24]}-{step}-{end}.npz'
    if cache.exists():
        with np.load(cache) as v:
            t=v['t']
            v={k:v[k] for k in names}
    else:
        t,v=w.simulate(deck,names,end,step)
        if end>.3:np.savez(cache,t=t,**v)
    if end<.3:
        z=w.interval(t,v,parts,end,end/2)
        print('probe',len(z['cards']),z['fundamental_W'])
        return
    windows=[]
    for stop in (end-.1,end):
        row=w.interval(t,v,parts,stop,.1)
        row['additional_W']=extra(t,v,stop)
        windows.append(row)
    print('drive',r['drive_mVpk'],'fundamental',[q['fundamental_W'] for q in windows],
          'plate',[q['derived']['V5_plate_W'] for q in windows],flush=True)
    if mode=='quiet':assert windows[-1]['fundamental_W']<.1
    if mode in ('drive','half'):assert windows[-1]['fundamental_W']>.01
    if mode=='clean':assert abs(windows[-1]['fundamental_W']-r['reference_W'])<.25
    assert max(q['max_step_us'] for q in windows)<=1000.01/step
    assert end>=.8
    r.update(windows=windows,release=False,hardware_verified=False)
    dump(f,r)
    cache.unlink(missing_ok=True)


if __name__=='__main__':
    path=Path(sys.argv[1])
    for arg in sys.argv[2:]:
        line,step,mode,end=arg.split(':')
        run(path,float(line) if '.' in line else int(line),int(step),mode,float(end))
