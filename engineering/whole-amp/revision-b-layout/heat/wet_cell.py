"""Read the verified wet-cell bias at each command. Do not infer chip dissipation from a signal macromodel."""
from pathlib import Path
import sys
from unittest.mock import patch
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'capture'))
from paths import E,R,read,dump,sha
sys.path.insert(0,str(R/'signal'))
import seed

SP=seed.cal.base.sp
NODES='vp vn bo be bbas abc ref target out plus minus dref db acin trim io unused'.split()


def replay(r,target):
    original=SP.cmd
    records=[]
    def capture(cmd):
        z=original(cmd)
        if cmd=='op':
            v={k:float(SP.vector('v('+k+')')[-1]) for k in NODES}
            v['vref_A']=float(SP.vector('i(vref)')[-1])
            records.append(v)
        return z
    with patch.object(SP,'cmd',capture):
        matrix,dc=seed.calibrated(r,target)
    assert len(records)==2 and abs(dc['out'])<.006 and abs(dc['be']-target)<.002
    assert max(abs(x-records[1][k]) for k,x in records[0].items())<5.e-5
    return records[0],abs(matrix[seed.cal.IDX,1,0])


def dissipation(x,total):
    legs={'R630':('acin','minus',1.e5),'R631':('plus','zero',1.e3),'R632':('minus','zero',1.e3),
        'R633':('trim','minus',150000.),'R635':('dref','zero',4320.),
        'R636':('bo','bbas',1000.),'R637':('ref','be',10000.),
        'R638':('bo','be',1.e5),'R639':('abc','vn',1.e6),
        'R634':('io','out',total),'RV630a':('ref','trim',43020.377714070615),
        'RV630b':('trim','zero',56979.622285929385)}
    v=dict(x,zero=0.)
    assert abs(v['vp']-15.)<1.e-5 and abs(v['vn']+15.)<1.e-5 and abs(v['ref']-5.)<1.e-5
    current={k:(v[a]-v[b])/r for k,(a,b,r) in legs.items()}
    watts={k:r*current[k]**2 for k,(_,_,r) in legs.items()}
    watts['RV630']=watts.pop('RV630a')+watts.pop('RV630b')
    watts['RV631']=watts['R634']*(1-200000/total)
    watts['R634']*=200000/total
    # Q630 and Q631 share the bias port. Account for the combined pair at its three accessible terminals.
    pair=-x['vref_A']-current['RV630a']-current['R637']
    mirror=pair-current['R635']
    assert .0005<mirror<.002
    watts['Q630']=(v['ref']-v['dref'])*current['R635']
    watts['Q631']=(v['ref']-v['db'])*mirror
    # Ignore amplifier input current at the emitter node in this KCL estimate.
    emitter=current['R637']+current['R638']
    collector=emitter+current['R636']
    watts['Q632']=max(0.,emitter*(v['be']-v['bbas'])+collector*(v['bbas']-v['abc']))
    abc=max(0.,collector-current['R639'])
    return dict(loss_W=watts,current_A=current,trim_total_ohm=total,reference_A=-x['vref_A'],
          mirror_A=mirror,control_A=abc,control_input_W=mirror*(v['db']-v['vn'])+abc*(v['abc']-v['vn']))


def run():
    src=R/'evidence/wet-verified.json'
    saved=read(src)
    seed.cal.base.FREQ=seed.cal.FREQ
    r=saved['matched_feedback_ohm']
    assert abs(r-224468.66)<.02
    rows=[]
    for ref in saved['solver_checks']:
        target=ref['target_V']
        v,g=replay(r,target)
        assert abs(g-ref['one_kHz'])<2.e-5 and abs(v['out']-ref['buffer_V'])<1.e-5
        row=dict(command_V=target,bias=v,gain=float(g),**dissipation(v,r))
        print('wet_cell.py',target,row['reference_A'],row['control_A'],row['mirror_A'],flush=True)
        rows.append(row)
    assert len(rows)==7
    dump(E/'loss-wet.json',dict(rows=rows,hardware_verified=False,release=False,
        inputs={p.name:sha(p) for p in (src,Path(__file__),Path(seed.__file__),Path(seed.cal.__file__))}))


if __name__=='__main__':run()
