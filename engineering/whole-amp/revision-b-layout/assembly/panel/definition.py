"""P1 knob-side mechanical frame, electrical pin map and board trial."""
from pathlib import Path
import json,csv,math,sys,hashlib
from collections import Counter
HERE=Path(__file__).resolve().parent
BASE=HERE.parent
LAYOUT=BASE.parent
WHOLE=LAYOUT.parent
DATA=BASE/'evidence'
CAD=BASE/'review'
PKG=BASE/'packages'
COMPACT=WHOLE/'mechanical/compact'
ENDS=WHOLE/'revision-b/evidence/panel-ends.csv'
HEAD=LAYOUT/'build-review/evidence/contacts.csv'
W,H=260.,50.
X,Y,Z=111.,103.5,364.6
# Clear the pilot at the left rear and the R31 opening at the right front.
EDGE=[[0,2],[2,0],[W-19,0],[W-9,3.5],[W,13.5],[W,H-2],[W-2,H],[6,H],[4,H-2],[4,31.5],[0,27.5]]
TOP=Z+1.6
DX,DY=270.95-X,144.12-Y
WIDTH,DEPTH,LENGTH=32.0,9.40,15.24
WINDOW=27.94
KEY_OFFSET=(6.5-4.5)*2.54
INSERTION=7.6
BLADE=27.45
NOTCH,NOTCH_DEPTH=1.07,8.89
# Contact plane is common to the blade and the socket. Trial mounting rail datum only.
SLOPE=math.atan(1.08/205.)
Z_TOP=266.20
# Translate the top edge such that the tongue end is at the selected insertion depth.
RISE=round((Z-LENGTH+INSERTION-Z_TOP)/math.cos(SLOPE),4)
KEY='Panel_P1'
# Pin names below specify actual net assignments. The EDAC numbering awaits a mating check.
# Seven absent terminals provide a key position and a voltage gap. The key must physically prevent reversal.
LOCAL_NETS={'CL_TREBLE_W','DR_TREBLE_W'}
ROW_A=['CL_TREBLE_TOP','CL_BASS_TOP','CL_BASS_BOTTOM','DR_GAIN_TOP','DR_TREBLE_TOP','DR_BASS_TOP','','','','']
ROW_B=['CL_G2','GND','DR_GAIN_W','GND','DR_BASS_BOTTOM','PRES_TOP','','','DIRTY_OUT','']
WET=['CTRL_RETURN','PANEL_WIPER','VREF5']
PH='JST_PH_S3B-PH-K_1x03_P2.00mm_Horizontal'
POT='Alpha_RV24AF_40_trial'
SOCKET='EDAC_395_020_keyed_trial'
def tip(a):return [round(t,5)for t in a]
def rows(path):return list(csv.DictReader(path.open(encoding='utf-8-sig')))
def source():
    f=json.loads((COMPACT/'evidence/fit.json').read_text())
    shafts=f['top']['controls']['shafts']
    contacts={(a['header'],int(a['pin'])):a['net']for a in rows(HEAD)}
    probes={r:{} for r in shafts}
    names={}
    for r in rows(ENDS):
        ref=r['control']
        lug=int(r['alpha_lug'])
        slot=int(r['slot'])
        net=r['current_net']
        if ref!='RV602':
            assert r['preserve_circuit']=='True' and net==r['original_net']
            assert contacts[('J101'+ref[2:],slot)]==net
        else:
            assert r['preserve_circuit']=='False' and WET[slot-1]==net
            assert r['original_net']==['WET_TOP','WET_W','GND'][slot-1]
        assert lug not in probes[ref]
        probes[ref][lug]=net
        names[ref]=[r['function'],r['part']]
    assert len(probes)==10 and all(sorted(p)==[1,2,3]for p in probes.values())
    assert list(probes['RV7'].values())==['DR_BASS_BOTTOM','GND','GND']
    assert probes['RV9'][3]=='PRES_TOP' and probes['RV9'][2]==probes['RV9'][1]=='GND'
    assert not set(WET)&set(ROW_A+ROW_B)
    nets=set(v for r,q in probes.items()if r!='RV602'for v in q.values())
    assert nets==(set(ROW_A+ROW_B)-{''})|LOCAL_NETS and len(nets)==14
    return shafts,probes,names
def design():
    shafts,probes,names=source()
    parts={}
    for ref,(x,y) in shafts.items():
        front=y<130
        s=1 if front else -1
        fn,original=names[ref]
        code=original.split('-')[3]
        q=dict(package=POT,xy=tip([x-X,y-Y]),back=False,angle=0 if front else 180,
               value=code,role=fn,requested=original,mpn='RV24AF-40 · '+code+' trial',pads=[])
        for lug in (1,2,3):
            angle=math.radians((lug-2)*25)
            dx=18.5*math.sin(angle)
            dy=18.5*math.cos(angle)
            q['pads'].append(dict(pin=str(lug),xy=tip([x-X+s*dx,y-Y+s*dy]),net=probes[ref][lug],drill=1.3,diam=2.4))
        parts[ref]=q
    pads=[]
    for row,nets in [('A',ROW_A),('B',ROW_B)]:
        for i,net in enumerate(nets):
            if net:pads.append(dict(pin=row+str(i+1),xy=tip([DX+(i-4.5)*2.54,DY+(-2.54 if row=='A'else 2.54)]),net=net,drill=1.1,diam=1.82))
    parts['J901']=dict(package=SOCKET,xy=[DX,DY],back=True,angle=0,mpn='395-020-520-201 · custom trial',
                       role='MAIN EDGE',value='13 fitted · 7 omitted',pads=pads)
    # At -90 degrees on the back, the side opening points to the right.
    # Local x increases down. KiCad mirrors the package about its local X axis.
    xx,yy=W-6.9,38.0
    wet=[dict(pin=str(i+1),xy=[xx,yy+2*i],net=net,drill=.75,diam=1.39)for i,net in enumerate(WET)]
    parts['J902']=dict(package=PH,xy=[xx,yy],back=True,angle=-90,role='REVERB READER',mpn='S3B-PH-K-S(LF)(SN)',value='PH 3',pads=wet)
    return parts
def padlist(parts):
    return [dict(q,ref=ref)for ref,p in parts.items()for q in p['pads']]
if __name__=='__main__':
    d=design()
    print('shafts',len(source()[0]),'contacts',Counter(p['net']for p in padlist(d)))
    for ref,p in d.items():print(ref,p['xy'],p['angle'],p['value'],','.join(q['net']for q in p['pads']))
