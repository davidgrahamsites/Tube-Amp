"""Assign layers and screen panel trials against the source pin list."""
from definition import *
from itertools import combinations
from tempfile import TemporaryDirectory
import subprocess
from math import dist
PITCH=.125
TRACE=.34
def segments(pads):
    groups={}
    for q in pads:
        if q['net']:groups.setdefault(q['net'],[]).append(q)
    # Connect each local common terminal directly before the longer runs to the socket.
    for net in ['DIRTY_OUT',*WET,'CL_G2','DR_GAIN_W','PRES_TOP','CL_TREBLE_W','DR_TREBLE_W','DR_GAIN_TOP',
                'CL_BASS_BOTTOM','CL_TREBLE_TOP','CL_BASS_TOP','DR_TREBLE_TOP','DR_BASS_BOTTOM','DR_BASS_TOP']:
        sites=groups.pop(net)
        linked=[sites[0]]
        while len(linked)<len(sites):
            _,a,b=min(((dist(a['xy'],b['xy']),a,b)for a in linked for b in sites if b not in linked),key=lambda v:v[0])
            yield net,a,b
            linked.append(b)
    assert list(groups)==['GND']
def floor(a,b):
    if 'DIRTY_OUT'in (a,b):return 4.05
    if ''in (a,b):return 1.0
    if (a in WET)!=(b in WET):return .67
    return .32
def line(v):return ' '.join(str(x)for x in v)+'\n'
def path(net,src,dst,layer,pads,done,engine):
    blocks=[[0.,27.5,4.,31.5,1.42],[4.,31.5,4.,48.,1.42],[4.,48.,6.,50.,1.42],[6.,50.,W-2.,50.,1.42]]
    blocks.extend([*a,*b,1.43]for a,b in zip(EDGE[2:4],EDGE[3:5]))
    for q in pads:
        if q['net']==net:continue
        padsize=q['diam']*.5*(math.sqrt(2) if q['pin']=='A1'or q['ref']=='J902'and q['pin']=='1'else 1)
        blocks.append([*q['xy'],*q['xy'],padsize+TRACE*.5+floor(net,q['net'])+.11])
    for trace in done:
        other=trace['net']
        if other==net:continue
        if trace['layer']!=layer and 'DIRTY_OUT'not in (net,other):continue
        for t,u in zip(trace['points'],trace['points'][1:]):
            blocks.append([*t,*u,TRACE+floor(net,other)+.11])
    edge=2.8 if net=='DIRTY_OUT'else 1.45
    engine.stdin.write(line([*src['xy'],*dst['xy'],edge,len(blocks)]))
    engine.stdin.write(''.join(map(line,blocks)))
    engine.stdin.flush()
    values=engine.stdout.readline().split()
    assert values
    if values==['miss']:return None
    points=[[float(a),float(b)]for a,b in zip(values[::2],values[1::2])]
    assert points[0]==src['xy'] and points[-1]==dst['xy']
    return dict(net=net,layer=layer,points=points,width=TRACE,
       ends=[j['ref']+'.'+j['pin']for j in [src,dst]],
       mm=round(sum(dist(a,b)for a,b in zip(points,points[1:])),5))
def connect(pads,engine):
    tracks=[]
    engine.stdin.write(line([W,H]))
    for net,a,b in segments(pads):
        lead=2 if net.startswith('CL_')else 3
        order=[lead,0,5,5-lead]
        if net in WET:order=[5,0,3,2]
        if net=='DIRTY_OUT':order=[0]
        for layer in order:
            result=path(net,a,b,layer,pads,tracks,engine)
            if result:
                tracks.append(result)
                print(net,result['ends'],layer,result['mm'])
                break
        else:raise RuntimeError(f"No path for {net} {a} {b}")
    return tracks
def route(pads):
    with TemporaryDirectory()as run:
        exe=Path(run)/'panel_grid'
        subprocess.run(['clang++','-std=c++17','-O3',str(HERE/'grid.cpp'),'-o',str(exe)],check=True)
        with subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)as tool:
            try:routes=connect(pads,tool)
            finally:tool.stdin.close()
            assert tool.wait()==0
    return routes
if __name__=='__main__':
    d=design()
    tracks=route(padlist(d))
    rec=dict(parts=d,routes=tracks,layers=6,reference_layers=[1,4],release=False)
    file=DATA/'panel.json'
    emitted=json.dumps(rec,sort_keys=True,separators=(',',':'))+'\n'
    if sys.argv[1:]==['--save']:file.write_text(emitted)
    assert emitted==file.read_text()
    print(len(tracks),'runs for',len(set(r['net']for r in tracks)),'nodes plus GND')
