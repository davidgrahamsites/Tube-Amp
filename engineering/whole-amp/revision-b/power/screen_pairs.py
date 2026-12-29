"""Compare independent R41 and R42 samples at a fixed pickup drive on the low lines."""
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import json
import sys
from threading import Event,Thread
import off_rating as off
from off_rating import p,c,model,cutoff

PAIR=((1800,1800),(1726,1726),(1726,1874),(1874,1726),(1874,1874))
DRIVE={108:10.994452626211979,198:11.022049903194105}


def one(folder,line,index,n):
    ra,rb=PAIR[index]
    base=p.m.OUT/f'playing-{line}.json'
    original=json.loads(base.read_text())['runs'][-1]
    initial=p.next_seed(original)
    initial['grade_half']=initial['cl_p1']/2.
    files=[Path(__file__),base]+[Path(m.__file__) for m in
              (off,model,c,cutoff,p,p.rated,p.parallel,p.meters,p.meters.sensor)]
    sources={x.name:sha256(x.read_bytes()).hexdigest() for x in files}
    def source(root,voltage,loop):
        net=off.modified(root,voltage,loop)
        for label,side,value in [('R41','A',ra),('R42','B',rb)]:
            ref=f'{label} screen_limited EL34_S{side} '
            assert net.count(ref+'1874\n')==1
            net=net.replace(ref+'1874\n',ref+str(value)+'\n')
        return net.replace('\n.end\n','\n* paired feeds '+sources[Path(__file__).name]+'\n.end\n')
    def adjusted(t,w,end,freq):
        rec=off.capture(t,w,end,freq)
        for item in rec['stress']:
            for side,r in zip('ab',(ra,rb)):
                # The shared recorder assumes 1,874 ohms. Both V*I and I^2*R scale as 1/R
                # for the same solved drop. Correct all stored statistics and nothing else.
                for kind in ('screen_feed_W','screen_R_W'):
                    item[side][kind]={k:x*1874/r for k,x in item[side][kind].items()}
                item[side]['screen_ohm']=r
        return rec
    def progress():
        api=off.SOLVE.__globals__['sp']
        while not done.wait(120.):
            last=next((v for v in reversed(api.logs[-50:]) if 'Reference value' in v),'')
            if last:print('sample',line,index,n,last.strip(),flush=True)
    opts={f'scr{index}':model.VERSIONS['C']}
    add=tuple(k for k in model.NODES if k not in p.LATE+p.rated.NODES)
    print('pair',line,ra,rb,n,flush=True)
    done=Event()
    worker=Thread(target=progress,daemon=True)
    with patch.dict(c.OPTIONS,opts),patch.object(c,'NET',model.trial_input),patch.object(p,'net',source),\
         patch.object(p,'capture',adjusted),patch.object(p,'LATE',p.LATE+add),patch.object(p.rated,'run_transient',off.checked):
        worker.start()
        try:
            r=p.analyze(folder,line,DRIVE[line],initial,n,end=.5,loop=f'scr{index}')
        except RuntimeError as exc:
            if 'Transient did not complete' not in str(exc):raise
            r=dict(incomplete=str(exc)[-540:])
        finally:
            done.set()
            worker.join()
    rec=dict(line_V=line,input_mVpk=DRIVE[line],R41_ohm=ra,R42_ohm=rb,steps=n,run=r,
             hashes=sources,hardware_verified=False,release=False,
             scope='Fixed drive, all other components of offC. Original warm seeds. End at 0.5 s. Use for sensitivity only. No amplitude adjustment or rated-output approval.')
    if 'incomplete' not in r:
        a,b=r['last_four_100ms'][-2:]
        rec.update(fundamental_W=b['power_W'],total_ac_W=b['total_AC_W'],
             change_W=b['power_W']-a['power_W'],THD_pct=b['distortion_pct'])
        print('pair result',ra,rb,rec['fundamental_W'],rec['change_W'],rec['THD_pct'],flush=True)
    (p.m.OUT/f'screen-pair-{line}-{index}-{n}.json').write_text(json.dumps(rec,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    for arg in sys.argv[3:]:
        number,steps=map(int,arg.split('/'))
        one(Path(sys.argv[1]),int(sys.argv[2]),number,steps)
