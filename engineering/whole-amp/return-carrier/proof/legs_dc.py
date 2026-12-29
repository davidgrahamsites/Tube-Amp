"""Force the two independent outputs through their own inductor and connector pads in LoopViz."""
from pathlib import Path
from dataclasses import replace
import sys
from math import dist
import json
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D.parent/'revision-b-layout/current'))
import adapter as a
from dissipation import loss
from loopviz.geometry import shapes


def prepare(file,thin,hot=80.):
    board=a.load_board(file)
    assert not board.warnings and not board.stackup.defaults_used
    copper=board.stackup.copper
    assert len(copper)==4
    if thin:
        copper=[replace(q,thickness_mm={.035:.030,.070:.060,.018:.015}[q.thickness_mm])for q in copper]
        tracks=[replace(t,width=.8*t.width,geom=shapes.segment(t.start,t.end,.8*t.width))for t in board.tracks]
        board=replace(board,stackup=replace(board.stackup,copper=copper),tracks=tracks)
    return board


def pass1(file,thin,h):
    board=prepare(file,thin)
    result=dict(board=a.sha(file),reader=a.version(),pitch_mm=h,thin=thin,temperature_C=80,
        foil=board.stackup.copper[0].thickness_mm,paths={},release=False,hardware_verified=False)
    for i in (1,2):
        src='U2.23' if i==1 else 'U2.21'
        key='P' if i==1 else 'N'
        choke='L'+str(i)
        cap='C'+str(i+16)+'.1'
        contact='J3.'+str(i)
        pts={'driver':[src,choke+'.1'],'before_cap':[choke+'.2',cap],'lead':[cap,contact],
             'after_inductor':[choke+'.2',contact]}
        rows={}
        for label,(p,q) in pts.items():
            opt=replace(a.settings(1.,h,15),direct_max_unknowns=115000)
            ohm,nw,s=a.solve_two_terminal(board,[p],[q],opt)
            assert not nw.warnings,(p,q,nw.warnings)
            assert ohm>0 and s.stats.residual<1.e-6
            pwr=loss(nw,s).sum()
            assert abs(pwr-ohm)<1.e-6*ohm
            rows[label]=dict(source=p,sink=q,mohm=1000*ohm,residual=s.stats.residual)
        rows['to_cap_mohm']=rows['driver']['mohm']+rows['before_cap']['mohm']
        rows['to_j3_mohm']=rows['driver']['mohm']+rows['after_inductor']['mohm']
        result['paths'][key]=rows
        print('legs_dc.py',h,thin,key,*[round(z,5)for z in (rows['driver']['mohm'],rows['to_cap_mohm'],rows['lead']['mohm'],rows['to_j3_mohm'])],flush=True)
    return result


if __name__=='__main__':
    f=Path(sys.argv[1])
    output=Path(sys.argv[2])
    for h in map(float,sys.argv[3:]):
        for thin in [False,True]:
            z=pass1(f,thin,h)
            path=output/('foil-'+z['board'][:10]+'-'+str(int(thin))+'-'+str(h)+'.json')
            path.write_text(json.dumps(z,indent=1)+'\n')
