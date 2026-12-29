"""Route the bridge, active feed and filter on front copper. Keep J2 upstream of U5."""
from board_model_g import READ,Layout,Path,pads,HERE,xy
import json,sys
sys.path.insert(0,str(HERE.parent/'design'))
from package import thermal_grid

G='GND'
P='VP'


class Fixed:
    def __init__(self,lp,positions):
        self.p=lp
        self.positions=positions
        self.tracks=[]
        self.vias=[]
        self.ends={}
        self.locked=set()
        self.local={}
        for r,pos in positions.items():
            for n,x,y,*_ in pads(pos,lp.shapes[r]):
                if n:self.local.setdefault(r+'.'+n,(lp.rows[r]['pins'][n],(x,y)))

    def point(self,name,p):
        if not isinstance(p,str):return p
        net,pt=self.local[p]
        assert net==name,(name,p,net)
        return pt

    def via(self,name,x,y,d=.6,h=.3):
        self.vias.append([name,x,y,d,h])
        return x,y

    def path(self,name,w,*pins,layer=0):
        pts=[self.point(name,p)for p in pins]
        for a,b in zip(pts,pts[1:]):
            dx,dy=[abs(j-i)for i,j in zip(a,b)]
            assert max(dx,dy)>1.e-5 and (min(dx,dy)<1.e-5 or abs(dx-dy)<1.e-5),(name,a,b)
            self.tracks.append([name,layer,w,list(a),list(b)])

    def jog(self,name,w,a,b,first=False,**kw):
        x,y=self.point(name,a)
        u,v=self.point(name,b)
        m=min(abs(u-x),abs(v-y))
        if m<.000001 or abs(abs(x-u)-abs(y-v))<.000001:
            return self.path(name,w,a,b,**kw)
        dx,dy=(m if u>x else -m),(m if v>y else -m)
        mid=(x+dx,y+dy)if first else (u-dx,v-dy)
        self.path(name,w,a,tuple(round(i,6)for i in mid),b,**kw)


def bridge(c):
    from bridge_g import outputs,bypass
    t,j,v=c.path,c.jog,c.via
    x,y=c.point(G,'U2.33')
    for i,jj,d,h in thermal_grid():v(G,round(x+i,3),round(y+jj,3),d,h)
    for p in [4,5,9,13,14,15,22,25,28]:
        pt='U2.'+str(p)
        t(G,.30,pt,(61.62 if p<=16 else 66.38,c.point(G,pt)[1]))
    outputs(c)
    bypass(c)
    t('GVDD',.4,'U2.6','U2.7')
    j('GVDD',.38,'U2.6','C12.1')
    j('GAIN20',.27,'U2.8','R7.1')
    j(G,.45,'C12.2',v(G,54.195,29.34),True)
    j(G,.31,'C122.2',(54.195,29.34),True,layer=7)
    j('MUTE',.24,'U2.12','D5.3')
    j(G,.35,'R7.2','C12.2',True)
    c.locked.update('GVDD GAIN20 LO_P LO_N OUTPL OUTNL OUTPR OUTNR BSPL BSNL BSPR BSNR'.split())


def feed(c):
    t,j,v=c.path,c.jog,c.via
    # Use the center length of both RPW lands. Step up in width only outside the package.
    t('RAW',.29,(68.15,49.99),'U5.5',(68.15,52.58))
    t('RAW',.52,(68.15,52.58),(68.15,52.99))
    j('RAW',.92,(68.15,52.99),'C30.1',True)
    j('RAW',1.4,'C30.1','J2.1')
    t(P,.29,(68.65,52.01),'U5.6',(68.65,49.43))
    t(P,.52,(68.65,49.43),(68.65,49.16))
    j(P,.93,(68.65,49.16),'C31.1')
    t(P,1.1,'C31.1','C32.1')
    for y in (44.95,46.3,47.65):
        t(P,.65,(68.575,y),v(P,69.91,y,.75,.35))
        t(G,.58,(65.625,y),v(G,66.94,y))
    t(G,.82,'C31.2','C32.2')
    t(G,.67,'C30.2',v(G,69.27,54.88,.75,.35))
    j(G,.24,'U5.4',v(G,66.69,52.08))
    t(G,.2,'U5.8','U5.9')
    t(G,.2,(69.30,51),v(G,70.08,51))
    j('RAMP',.21,'U5.7','R35.1')
    t('RAMP_C',.26,'R35.2',(71.19,53.63),(72.78,55.22),'C33.1')
    t('RAMP_C',.26,(72.78,55.22),(73.4,54.6),(76.02,54.6),(76.57,55.15),'C34.1')
    t(G,.34,'C33.2',v(G,74.68,57.62))
    t(G,.34,'C34.2',v(G,78.47,57.62))
    for n in (1,2,3):
        t('UV'+str(n),.25,'R'+str(n+29)+'.2','R'+str(n+30)+'.1')
    j('UV4',.24,'R33.2','R34.1',True)
    j('EN5',.2,'R34.2','R36.1')
    t('EN5',.2,'R34.2',(64.69,49.785),(65.97,49.785),(66.485,50.3),'U5.1')
    t('OV5',.21,'R36.2','R37.1')
    j('OV5',.2,'U5.2',v('OV5',66.46,51.035))
    j('OV5',.22,'R36.2',v('OV5',64.76,49.02))
    j('OV5',.22,(66.46,51.035),(64.76,49.02),True,layer=7)
    c.locked.update('EN5 OV5 UV1 UV2 UV3 UV4 RAMP RAMP_C'.split())


def filter_input(c):
    t,j,v=c.path,c.jog,c.via
    t('FX_LV_GAIN_OUT',.36,'J1.1','C1.1')
    j('AC_ON',.26,'R3.1','K2.4',True)
    t('DIV',.26,'R3.2',(23.7,26),'R5.1')
    t('DIV',.26,(23.7,26),'R4.1')
    t('SUM_LP',.26,'R5.2',(28,26),'R6.1')
    j('SUM_LP',.26,(28,26),'C6.1')
    j('SUM_LP',.26,'C6.1','C5.1',True)
    t('SUM_LP',.26,'C5.1','C4.1')
    j('EQ_OUT',.27,'C6.2','C5.2',True)
    t('EQ_OUT',.27,'C5.2','C4.2')
    j('EQ_OUT',.27,'C6.2','U1.1',True)
    t('EQ_OUT',.32,'U1.1','U1.2')
    j('EQ_OUT',.27,'C4.2','TP2.1',True)
    j('EQ_OUT',.27,'TP2.1','C10.1',True)
    t('LP_IN',.26,'R6.2',(29.64,31),(30.275,31.635),'U1.3')
    t('LP_IN',.26,(30.275,31.635),(30.275,34.3))
    j('LP_IN',.26,(30.275,34.3),'C7.1')
    t('LP_IN',.26,'C7.1','C8.1')
    j('LP_IN',.26,'C8.1','C9.1')
    t('EQMID',.26,'U1.7','U1.6',(36.68,31.635),(36.49,31.825),(36.49,38.82),(36,39.31),'TP1.1')
    t('EQMID',.28,'TP1.1',(34,42),(30.625,42),'C9.2')
    j('EQMID',.26,'C9.2','C8.2',True)
    t('EQMID',.26,'C8.2','C7.2')
    j('EQMID',.26,'R4.2','C7.2')
    t('BIAS5',.27,'U1.5',(40.25,32.905),(41,33.655),'R17.2')
    t('MID_RAW',.27,'R17.1',(41,40.325),'R1.2','R2.1')
    t(G,.52,'U1.4',v(G,33.525,34.27))
    t(G,.44,'TP3.1',v(G,11.75,34))
    j('VA',.55,'C3.1','U1.8')
    t('VA',.52,'C3.1',v('VA',38.65,24.96))
    t(G,.52,'C3.2',v(G,40.55,24.96))
    j('AC_P',.32,'C10.2','R18.1',True)
    j('AC_N',.32,'C11.2','R19.1',True)
    c.locked.update('FX_LV_GAIN_OUT AC_ON DIV SUM_LP LP_IN BIAS5'.split())


def make(lp,positions):
    c=Fixed(lp,positions)
    bridge(c)
    feed(c)
    filter_input(c)
    from escape_g import breakouts
    breakouts(c)
    return c


if __name__=='__main__':
    assert __debug__
    target=Path(sys.argv[1]).resolve()
    assert target.name=='carrier-g'
    ol=Layout(target)
    poses=READ(target/'both.json')['positions']
    c=make(ol,poses)
    fixed=dict(positions=poses,ends=c.ends,tracks=c.tracks,vias=c.vias,locked=sorted(c.locked))
    (target/'fixed.json').write_text(json.dumps(fixed,indent=1)+'\n')
    print('fixed_g.py',len(c.tracks),'traces',len(c.vias),'vias',len(c.locked),'closed nets')
