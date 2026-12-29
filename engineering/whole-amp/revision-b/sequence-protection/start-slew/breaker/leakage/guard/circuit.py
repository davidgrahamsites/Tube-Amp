"""Add a low-voltage current sink and a second current detector. Keep both old trips."""
from pathlib import Path
from unittest.mock import patch
import sys
HERE=Path(__file__).resolve().parent
E=HERE/'evidence'
sys.path.insert(0,str(HERE.parent))
import feed,solve,final501,replay_checked,startup501
a=feed.a

def insert(net,p,boot=False):
    node='port' if boot else 'aftercut'
    z=[]
    if not p.get('no_sink'):
        # Upper and lower devices each limit their own current, with full voltage rating.
        high=p.get('hot',False)
        vt=p.get('vt',4.5 if high else 2)
        kp=p.get('kp',.016 if high else .006)
        rs=p.get('rs',4653 if high else 4747)
        cap=p.get('cap',20)
        if not p.get('device'):
            # Independent low- and high-burden envelopes. Use a smooth current limit.
            maximum=p.get('sat',.001 if high else .0003)
            r=p.get('slope',9000 if high else 11000)
            z.extend([f'Bdivert {node} 0 I={maximum}*tanh(V({node})/({maximum}*{r}))',
                      f'Cdivert {node} 0 {cap}p'])
        else:
            z.append(f'.model SINKGUARD NMOS LEVEL=1 VTO=-{vt} KP={kp} LAMBDA=0')
        for i,(h,l) in enumerate(() if not p.get("device") else ((node,'sinkmid'),('sinkmid','0'))):
            z.extend([f'Mguard{i} {h} {l} set{i} set{i} SINKGUARD',f'Rset{i} set{i} {l} {rs}',
                      f'Cguard{i} {h} {l} {cap}p',f'Cinlim{i} set{i} {l} 100p'])
            if p.get('short_leg')==i:z.append(f'Rlinkg{i} {h} {l} .01')
    if p.get('oc',True) and not p.get('no_edge'):
        # Estimate the change in differential current. Reference the existing shunt only.
        tau=p.get('tau',20)
        edge=p.get('edge',.38)
        z.extend(['Bsafe fast 0 V=max(-.2,min(1.25,V(r4read_ref)))',
                  'Rfront fast front 1k','Cfront front 0 1n',
                  f'Rlag fast lag {tau}k','Clag lag 0 1n',
                  'Edelta delta 0 front lag 1',f'Vedgeguard limit 0 {edge}',
                  'Vtriphi triphi 0 1','Sedgeguard triphi tripedge delta limit OVSW',
                  'Rtrip tripedge 0 100','Rdeglitch tripedge clean 3k','Cdeglitch clean 0 1n',
                  'Sclean r4hold 0 clean 0 CLEAR'])
    return a.swap(net,'.end','\n'.join(z)+'\n.end')

def deck(p):return insert(feed.build(p),p)
def one(p):
    with patch.object(solve,'build',deck):return solve.one(p)
