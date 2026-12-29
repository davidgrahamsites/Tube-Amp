"""Contact numbering, control destinations and the integral card extension."""
import sys,json,math,os,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'panel'))
from definition import BASE,DATA,CAD,RISE,ROW_A,ROW_B,LOCAL_NETS,KEY_OFFSET,NOTCH,NOTCH_DEPTH,BLADE,DX,X,source
MAIN=CAD/'Main_B.kicad_pcb'
FILE=CAD/'Main_P1.kicad_pcb'
LIB=CAD/'Renegade_P1.pretty'
PART='Panel_card_395_020_trial'
ENTRY='J1090'
DISPLACED=['J101'+str(i)for i in range(1,10)]
AXIS=round(432-(X+DX),4)
L=round(AXIS-BLADE/2,5)
R=round(AXIS+BLADE/2,5)
SLOT=round(AXIS-KEY_OFFSET,5)
Y=-RISE
def rounded(x):return round(x,5)
def contour():
    a,b=rounded(SLOT-NOTCH/2),rounded(SLOT+NOTCH/2)
    v=rounded(Y+NOTCH_DEPTH)
    return [[0,0],[L-5,0],[L,-5],[L,Y],[a,Y],[a,v],[b,v],[b,Y],[R,Y],[R,-5],[R+5,0],[398,0]]
def contacts():
    result={}
    for row,side,nets in [('A','F.Cu',ROW_A),('B','B.Cu',ROW_B)]:
        for i,net in enumerate(nets):
            if not net:continue
            pin=row+str(i+1)
            x=rounded(AXIS-(i-4.5)*2.54)
            inset=2.65 if net=='DIRTY_OUT'else 1.2
            y=rounded(Y+(inset+NOTCH_DEPTH)*.5)
            landing=rounded(Y+(12.15 if row=='A' else 15.85))
            x2=x if row=='A'or net=='DIRTY_OUT'else rounded(x-1.27)
            line=[[x,rounded(Y+NOTCH_DEPTH-.24)]]
            if x!=x2:line.extend([[x,rounded(Y+NOTCH_DEPTH+.21)],[x2,rounded(Y+NOTCH_DEPTH+1.48)]])
            line.append([x2,landing])
            result[pin]=dict(layer=side,net=net,center=[x,y],size=[1.4,rounded(NOTCH_DEPTH-inset)],
                   inset=inset,via=line[-1],stub=line)
    assert len(result)==13 and len(set(p['net']for p in result.values()))==12
    for t in result.values():
        x=t['center'][0]
        assert min(R-x,x-L,abs(x-SLOT)-NOTCH/2)-.7>=(2.5 if t['net']=='DIRTY_OUT'else 1)
    return result
def original():
    return json.loads((DATA/'native.json').read_text())['boards']['main']
def oldpads(main):
    q={}
    for ref in DISPLACED:
        for p in main['parts'][ref]['pads']:
            if p['pin'] in ('1','2','3'):
                q[ref+'.'+p['pin']]=dict(net=p['net'],xy=p['xy'])
    nets={v['net'] for v in contacts().values()}
    assert len(q)==27 and nets|LOCAL_NETS==set(t['net']for t in q.values())
    return q
def destinations():
    panels=contacts()
    links=oldpads(original())
    result={}
    for t,p in panels.items():
        if p['net']=='GND':continue
        candidates={k:v for k,v in links.items() if v['net']==p['net']}
        key=min(candidates,key=lambda k:math.dist(candidates[k]['xy'],p['via']))
        result[t]=dict(p,target=key,to=candidates[key]['xy'])
    return result
if __name__=='__main__':print(contour(),destinations())
