"""Verify the five-port calculation with direct SPICE runs. Use the isolated DC solutions as guesses."""
from pathlib import Path
import sys
import json
import numpy as np
import response as r
from unittest.mock import patch

b=r.b
p=r.p
ac=p.ac
NAMES=('pi_p1','pi_p2','pi_k','pi_g1','pi_g2','pi_tail_top','nfb_node','ot_4','ot_pa','ot_pb',
       'el34_sa','el34_sb','el34_ga','el34_gb','k_a','k_b')


def helper(folder,d):
    full,drive=b.norton.split(d)
    _,_,_,_,_,info=b.norton.equivalent(folder,drive)
    f,z,bias=ac.run_ac(full,NAMES,sweep='lin 1 1000 1000')
    ac.SP.cmd('remcirc')
    bias.update(info['dc'])
    for suffix in ('','b20'):
        for k,x in [('high18',5.),('low18',-5.),('plus18',4.),('minus18',-4.),('rail18',-6.16),
                    ('island13',-6.16),('gate13',-24.16),('shaped23',-24.16),('pole23',-24.16)]:
            bias[k+suffix]=x
    guess=['.nodeset v('+k+')='+str(v) for k,v in bias.items() if k!='eqmid' and k!='eq2_out']
    return ac.append_elements(d,guess+['.options itl1=250'])


def check(folder,line,idx,items):
    source,copper=p.source(folder,b.read(folder,line))
    w,d,err=p.options(source,copper,False)[idx]
    f,z,dc,drift=b.get(folder,d)
    seeded=helper(folder,d)
    log=[]
    action=ac.SP.cmd
    def issue(cmd):
        if cmd=='op':
            action('optran 1 0 0 1n 200n 0')
        result=action(cmd)
        if cmd=='op':
            rows=ac.SP.vector('v(ot_pa)')
            if len(rows)==0 or any('Error' in x for x in ac.SP.logs[-15:]):
                raise ValueError(ac.SP.logs[-12:])
            for node in ('ot_pa','pi_p1','pi_p2'):
                assert abs(ac.SP.vector('v('+node+')')[-1]-dc[node])<.002,(node,ac.SP.vector('v('+node+')')[-1],dc[node])
        return result
    for k,cfg in enumerate(items):
        ac.SP.logs.clear()
        print('probe',idx,cfg,flush=True)
        with patch.object(ac.SP,'cmd',issue):
            test=r.pr.compare(seeded,w['tap'],f,z,*cfg,check=k==0 and w['tap']==8)
        log.append(test)
        print('agreement',test['max_dB_or_deg'],test['test']['peak_dB_1k_to_100k'],flush=True)
    return log


if __name__=='__main__':
    folder=Path(sys.argv[1])
    line=sys.argv[2]
    seq=[(.5,'rated',100,12,None),(1.,p.loads(8)[-1],100,12,None),
         (0.,'rated_cable',47,0,None),(1.,'rising_cable',220,22,(5.6,470))]
    q=check(folder,line,3,seq)
    (folder/f'joined-{line}.json').write_text(json.dumps(q,allow_nan=False))
