"""Route F in a new staging project. The three signaled paths stay on front copper."""
from pathlib import Path
from unittest.mock import patch
import sys,json
D=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(D/'revision-e'))
import board_e as e
from board_e import native,place,before,tracks_t05,paths_t05,nameplate,c
k=native.k
ADDED={'R17':e.POSE,'R18':(52.62,30.575,-90),'R19':(52.62,36.025,90),'J7':(42.95,52.7,180)}
ORIGINS={'C10':(46.68,28.3,0),'C11':(46.68,38.,0)}
LABELS={'R17':(39.1,36.15),'R18':(52.34,25.83),'R19':(53.22,39.42),'J7':(35.,52.7),
        'C12':(54.35,27.66),'C11':(50.3,43.58)}
VIA=tracks_t05.Copper.via
JOG=tracks_t05.Copper.jog
GROUND=(54.02,30.)
PATH=e.ORIGINAL


def via(self,net,x,y,*args,**kw):
    if net=='BENCH_15V'and (x,y)==(39.5,37.32):return (x,y)
    if net=='GND' and (x,y)==(53.73,30.):x,y=GROUND
    return VIA(self,net,x,y,*args,**kw)


def jog(self,net,width,a,b,*args,**kw):
    if net in ('LINP','LINN'):
        key,ref=('AC_P','R18') if net=='LINP' else ('AC_N','R19')
        assert a==('C10.2' if key=='AC_P'else 'C11.2')
        JOG(self,key,width,a,ref+'.1')
    else:JOG(self,net,width,a,b,*args,**kw)


def path(self,net,width,*pins,layer=k.F_Cu):
    if net=='BENCH_15V'and pins[0]=='R1.1':
        assert pins[1]==(39.5,37.32)
        PATH(self,'R1_TOP',.32,'R1.1',(38.95,38.675),(38.45,39.175),'J7.2')
    elif net in ('LINP','LINN'):
        r,y,h=('R18.2',32.25,32.975) if net=='LINP'else ('R19.2',34.35,33.625)
        assert pins[0]==(53,h)
        PATH(self,net,width,r,(53.93,y),(54.655,h),pins[-1])
    else:e.path(self,net,width,*pins,layer=layer)


def marks(board):
    e.marks(board)
    face=set()
    for label in board.GetDrawings():
        if isinstance(label,k.PCB_TEXT) and label.GetText().startswith('T05-E'):
            label.SetText('T05-F'+label.GetText()[5:])
            face.add(label.GetLayer())
    assert face=={k.F_SilkS,k.B_SilkS}
    for side in sorted(face):
        for word,x,y in [('BIAS',40.70,49.50),('R1',38.45,55.40),('+15',42.95,55.40)]:
            mark=k.PCB_TEXT(board)
            mark.SetText(word)
            mark.SetTextSize(native.mm((.9,.9)))
            mark.SetTextThickness(k.FromMM(.145))
            mark.SetPosition(tracks_t05.machine((x,y)))
            mark.SetLayer(side)
            mark.SetMirrored(side==k.B_SilkS)
            mark.SetUuid(nameplate.stamp('T05-F/mark/'+str(side)+'/'+word))
            board.Add(mark)


def run(home):
    assert D.parents[2] not in home.parents and home.name=='carrier-f'
    assert json.loads((home/'identity.json').read_text())['revision']=='T05-F'
    refs,pins,nets=native.physical(home)
    assert len(nets)==35 and sum(map(len,pins.values()))==153
    assert {k for k,v in refs.items()if v.findtext('footprint')=='T05_Study:R_1206_Panasonic_ERA8'}=={'R18','R19'}
    with patch.dict(before.POS,ADDED),patch.dict(before.LABELS,LABELS):
        poses=place.place()
        poses.update({r:(place.OX+x,place.OY+y,a)for r,(x,y,a)in {**before.POS,**ORIGINS}.items()})
        assert len(poses)==len(refs)==65
        with patch.object(place,'place',return_value=poses),patch.dict(c.ACCESS,e.old.ENTRY), \
             patch.multiple(tracks_t05.Copper,point=c.point,path=path,via=via,jog=jog), \
             patch.object(paths_t05,'route',c.route),patch.object(nameplate,'marks',marks),patch.object(native,'TAG','T05-F'):
            native.build(home)


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]).resolve())
