"""Add copper before the shunts and in series with the low winding. Fix the trim on nominal cold copper."""
from pathlib import Path
from dataclasses import dataclass
from math import isclose
import json
import os
import resource
import sys
import rescale as r
from rescale import HERE,sha,rm,solve

HASH={**r.HASH,Path(__file__).name:sha(Path(__file__))}
K=1.2358


@dataclass
class Copper:
    before:float
    winding:float
    spread:float

    def __call__(self,q,cold,active,transient):
        assert 0<=self.before<.035 and 0<=self.winding<.026
        assert .5<=self.spread<=1.5
        assert q['hz']==20000 and q['side'] in (0,1)
        x=self.spread*(1 if q['side']==0 else 1/K)
        legs=[self.before/K,self.before*x]
        pair=[self.winding/K,self.winding*x]
        def add(net,i):
            d=net
            for name,value in (('Rbridgep',legs[i]),('Rbridgen',legs[i]),('Rlowcopper',pair[i])):
                line,=[s for s in net.splitlines()if s.startswith(name+' ')]
                pre=float(line.split()[-1])
                if name=='Rlowcopper':
                    assert abs(pre-q['low']*(1+.00393*q['rise_K']*i))<1.e-10
                else:
                    expected=q['switch_ohm']+q['choke_ohm'] if i else q['room_switch_ohm']+q['cal_choke_ohm']
                    assert abs(pre-expected)<1.e-10
                d=rm.replace(d,name,pre+value)
            return d
        q['copper']=dict(before_at_80C_ohm=self.before,pair_at_80C_ohm=self.winding,
            factor=K,spread=self.spread,cold_before_ohm=legs[0],cold_pair_ohm=pair[0],
            actual_before_ohm=legs[1],actual_pair_ohm=pair[1])
        return add(cold,0),add(active,1),add(transient,1)


def split(q,row):
    # carrier_meter groups all resistance beyond the switch into choke and winding terms.
    x=q['copper']
    losses=row['losses_W']
    before=sum(losses.values())
    for side,label in [('positive','P'),('negative','N')]:
        extra=x['actual_before_ohm']*row['rms_A'][side]**2
        losses['choke_'+label]-=extra
        losses['board_'+label]=extra
        assert isclose(losses['choke_'+label],q['choke_ohm']*row['rms_A'][side]**2,abs_tol=1e-11)
    losses['board_pair']=x['actual_pair_ohm']*row['rms_A']['low']**2
    losses['low']-=losses['board_pair']
    assert isclose(losses['low'],q['low']*(1+.00393*q['rise_K'])*row['rms_A']['low']**2,abs_tol=1e-11)
    assert isclose(before,sum(losses.values()),abs_tol=1e-13)and min(losses.values())>=0


def single(folder,tag,member,n,count,grade,cg,before_mohm,pair_mohm,spread):
    assert 1<=member<=2 and 600<=n<=2400 and 18<=count and n*count<=432000
    wire=Copper(before_mohm/1000,pair_mohm/1000,spread)
    q,fit,d=r.build(folder,'selected',member,grade,cg=cg,wire=wire)
    print('wire.py',tag,member,n,count,fit['trim_ohm'],fit['transient'][:15],flush=True)
    obs=solve.measure(d,q,n,count)
    for row in obs['loads']:split(q,row)
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print('wire.py done',tag,obs['levels'][0]['peak_V'],obs['levels'][-1]['peak_V'],
          obs['minimum']['margin_V'],'peak RSS',rss,flush=True)
    assert rss<350000000 and HASH['wire.py']==sha(Path(__file__))
    rec=dict(name=tag,member=member,design='selected',request=q,fit=fit,steps=n,cycles=count,
             inputs=HASH,results=obs,release=False,hardware_verified=False)
    (HERE/f'{tag}.json').write_text(json.dumps(rec,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')


if __name__=='__main__':
    assert __debug__ and all(os.environ.get(k)=='1' for k in
       ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS'))
    folder,tag,member,n,count,grade,cg,before,pair,spread=sys.argv[1:]
    assert tag.replace('-','').isalnum()
    single(Path(folder),tag,int(member),int(n),int(count),grade,*map(float,(cg,before,pair,spread)))
