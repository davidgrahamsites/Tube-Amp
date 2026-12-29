"""Combine the split primary receiver with an independent upstream trip."""
from unittest.mock import patch
import sys
import auxiliary as a
from measure import measure
sys.path.insert(0,str(a.HERE.parent/'independent/expiry'))
import trial

def split(p):
    cfg=trial.chosen(event=p.get('event','rise'),initial=p.get('initial',285.424),
        supervisor_us=p.get('monitor',10),phase_us=p.get('phase',2.4),
        failed=p.get('fail',''),bleed=p.get('bleed','B'),force=p.get('force','dc'),
        stuck=p.get('stuck',''),sensor=p.get('sensor','healthy'),law=p.get('law',1),
        bus=p.get('bus',550),cap_u=p.get('uf',45))
    if p.get('main_oc'):cfg.update(oc=True,sensor='start')
    d=trial.build(cfg)
    if p.get('weld'):d=a.swap(d,'.end','Rjam screen aftercut .010\n.end')
    if p.get('frozen'):d=a.swap(d,'Vone one 0 1','Vone one 0 1\nVstuck lat 0 1')
    return d

def params(**kw):
    return dict(dict(gate_ohm=172,cap_nF=10,gd_pF=36,bleed_ohm=8610.,monitor=10),**kw)

def test(p):
    with patch.object(a,'primary',split):
        return measure(p)
if __name__=='__main__':
    for x in [dict(no_arm=True,off=True,initial=0,pull_open=True,cap_nF=8),
        dict(link='float',oc=False,pull_open=True,restore=True,fail='both'),
        dict(stuck='both',event='guard',oc=False,initial=267),dict(event='guard',oc=False,initial=267,aux_weld=True)]:
        d=test(params(**x))
        print(*(d[k] for k in ['peak_A','gate_V','end_latch_V','port_delay_us','gate_tail_V','main_gate_V','port_tail_A']),flush=True)
