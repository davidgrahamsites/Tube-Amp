"""Measure source-to-pin copper resistance in each named branch. No component models."""
import csv
import sys
from math import isfinite
import numpy as np
from adapter import ROOT,E,read,dump,sha,pcb,actual,version,finish,settings,solve_two_terminal
from dissipation import loss,BARREL

LEDGER=ROOT.parents[1]/'revision-b/evidence/conductor-ledger.csv'
BRIDGE={'BRIDGE_POS','BRIDGE_NEG','CTRL_AC1','CTRL_AC2'}


def solve(board,net,a,b,amp,h,wall):
    for p in a+b:
        pads=board.find_pads(*p.split('.'))
        assert pads and all(g.net==net for g in pads),(net,p)
    ohms,nw,sol=solve_two_terminal(board,a,b,settings(amp,h,wall))
    assert isfinite(ohms) and ohms>0
    watts=loss(nw,sol)
    assert abs(sum(watts)-ohms*amp**2)<max(1e-10,ohms*amp**2*1e-5)
    assert sol.stats.residual<1e-6
    holes=nw.kind==BARREL
    through=np.abs(sol.link_current[holes])
    return dict(mohm=ohms*1.e3,drop_mV=ohms*amp*1.e3,mW=ohms*amp**2*1.e3,
        wall_mW=float(watts[holes].sum()*1.e3),max_barrel_A=float(through.max(initial=0.)),
        residual=sol.stats.residual,integral_mW=float(watts.sum()*1.e3),warnings=nw.warnings)


def check(tag,h):
    rev=version()
    assert .04<=h<=.125
    pinfile=ROOT/'points.json'
    names=read(pinfile)[tag]
    with LEDGER.open() as f:
        ledger={r['net']:r for r in csv.DictReader(f) if r['drawing']==tag and r['assumed_A']}
    assert set(ledger)==set(names)|(BRIDGE if tag=='power' else set())
    board=actual(tag)
    raw=sha(pcb(tag))
    thin=finish(board)
    groups={}
    for net,nodes in names.items():
        amp=float(ledger[net]['assumed_A'])
        target=float(ledger[net]['allowed_mohm'])
        width=min((t.width for t in thin.tracks if t.net==net),default=10.)
        # Require at least three cells across every finished trace.
        step=min(h,.075 if width<3*h else h)
        assert 3*step<=width
        src,*end=nodes.split()
        checked=[]
        for sink in end:
            entry=dict(source=src,sink=sink)
            for key,b,wall in [('nominal',board,20),('reduced',thin,15)]:
                entry[key]=solve(b,net,src.split('+'),sink.split('+'),amp,step,wall)
                assert not entry[key]['warnings'],(net,entry[key]['warnings'])
            checked.append(entry)
        peak=max(t['reduced']['mohm']for t in checked)
        groups[net]=dict(amp=amp,cell_mm=step,budget_mohm=target,worst_mohm=peak,paths=checked,
            within_copper_budget=peak<target)
        print(tag,net,len(checked),round(peak,4),target,'above' if peak>=target else 'below',flush=True)
    assert raw==sha(pcb(tag))
    dest=E/(tag+'-branches.json')
    dump(dest,dict(tag=tag,pcb_hash=raw,ledger=sha(LEDGER),pins=sha(pinfile),revision=rev,cell_mm=h,
        groups=groups,hardware_verified=False,release=False))
    print(tag,'saved',sum(len(x['paths']) for x in groups.values()),'comparisons',flush=True)


if __name__=='__main__':
    check(sys.argv[1],float(sys.argv[2]))
