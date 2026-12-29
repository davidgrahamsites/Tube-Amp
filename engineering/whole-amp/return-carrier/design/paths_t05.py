"""Join the filter, bridge, controls, winding feed and local bypass groups."""
from package import thermal_grid
from tracks_t05 import Copper,G,P


def route(board,lookup,folder):
    c=Copper(board,lookup)
    c.layers()
    x,y=c.point(G,'U2.33')
    for i,j,d,h in thermal_grid():c.via(G,round(x+i,3),round(y+j,3),d,h)
    for p in [4,5,9,13,14,15,22,25,28]:
        pt='U2.'+str(p)
        c.path(G,.30,pt,(61.62 if p<=16 else 66.38,c.point(G,pt)[1]))
    outputs(c)
    bypass(c)
    controls(c)
    inputs(c)


def outputs(c):
    t,j,v=c.path,c.jog,c.via
    # Keep each flying capacitor across its own output and driver pair.
    for tag,p,y,cap,step in [('PL',23,32.975,'C13',-1),('NL',21,34.275,'C14',1)]:
        boot='BS'+tag
        out='OUT'+tag
        t(boot,.30,'U2.'+str(p-step),(68.97,round(y+step*.65,3)))
        j(boot,.34,(68.97,round(y+step*.65,3)),cap+'.1',True)
        t(out,.30,'U2.'+str(p),(69.00,y))
        t(out,.44,(69.00,y),(69.52,y))
        t(out,.80,(69.52,y),(72.53,y))
        t(out,.75,cap+'.2',(72.53,y))
        a=(73.1,y)
        b=(73.7,round(y+step*.60,3))
        t(out,1.0,(72.53,y),a,b)
        j(out,1.93,b,'L1.1'if p==23 else 'L2.1',True)
    t('BSPR',.30,'U2.30',(69.1,28.425),(70.575,26.95),'C15.1')
    t('OUTPR',.30,'U2.29',(69.37,29.075),(70.38,28.065),(72.35,28.065),(72.65,27.765),'C15.2')
    t('OUTNR',.30,'U2.27',(69.4,30.375),(70.45,29.325),'C16.2')
    t('BSNR',.30,'U2.26',(69.5,31.025),(70.02,30.505),(72.35,30.505),(72.65,30.205),'C16.1')
    for i,(name,y,dy)in enumerate([('LO_P',27.7,1),('LO_N',39.55,-1)]):
        ref='C'+str(17+i)
        t(name,2.40,'L'+str(i+1)+'.2',ref+'.1')
        a=(92.675,round(y+3.625*dy,3))
        t(name,2.03,ref+'.1',a)
        j(name,2.35,a,'J3.'+str(i+1))
        for q in (-1.15,0,1.15):
            b=(94.95,round(y+q,3))
            t(G,.78,(93.15,b[1]),v(G,*b,.75,.35))


def bypass(c):
    t,j,v=c.path,c.jog,c.via
    # PVCC and AVCC banks. Keep each return beside its own supply path.
    t(P,.3,'U2.31','U2.32')
    t(P,.68,'U2.32',(67.7,25.7))
    j(P,.78,(67.7,25.7),'C22.1',True)
    t(P,.91,'C22.1','C23.1')
    j(P,1.19,'C23.1','C24.1')
    t(G,.9,'C22.2','C23.2')
    for y in (24.3,21.95):
        t(P,.68,(67.55,y),v(P,66.21,y,.75,.35))
        t(G,.68,(69.45,y),v(G,70.79,y,.75,.35))
    for x in (68.08,67.32):t(P,.30,(x,35.575),(x,36.225),(x,36.875))
    t(P,.3,'U2.19',(68.6,35.575),(69.15,36.125))
    t(P,.64,'U2.18',(68.9,36.225))
    t(P,.72,'U2.17',(68.95,36.875))
    j(P,.86,(68.95,36.875),'C19.1',True)
    t(P,.90,'C19.1','C20.1')
    j(P,1.23,'C20.1','C21.1')
    t(G,.83,'C19.2','C20.2')
    for y in (38.2,40.55):
        t(P,.67,(70.05,y),v(P,68.71,y,.75,.35))
        t(G,.67,(71.95,y),v(G,73.29,y,.75,.35))
    j(P,.59,'U2.17','C25.1')
    j(P,.74,'C25.1','C26.1')
    j(G,.75,'C25.2','C26.2')
    t(P,.65,'C26.1',v(P,67.99,42.35,.75,.35))
    t(G,.65,'C26.2',v(G,62.19,42.35,.75,.35))
    t(G,.68,'C25.2',v(G,63.46,39.60,.75,.35))
    j(P,1.65,'J2.1','C21.1',True)


def controls(c):
    t,j,v=c.path,c.jog,c.via
    j('MODE_BD',.26,'R8.2','U2.1')
    t(P,.4,'R8.1',v(P,57.175,21.4))
    t(P,.4,'R9.1',v(P,50.975,23.8))
    j('SD_CMD',.3,'J4.2','R10.1')
    j('SD_CMD',.3,'R10.1','R11.1')
    t(G,.35,'R10.2',v(G,48.42,15.7))
    t('SDZ',.27,'R11.2',(56.225,24.7),'R12.1')
    j('SDZ',.26,'R11.2','TP5.1')
    t('SDZ',.27,'R12.1',(56.925,26.125),(58.575,27.775),'U2.2')
    t(G,.32,'R12.2',v(G,54,25.4))
    t('FAULTZ',.26,'R9.2',(52.625,25.55),(55.5,28.425),'U2.3')
    j('FAULTZ',.26,'R9.2','TP4.1')
    t('GVDD',.4,'U2.6','U2.7')
    j('GVDD',.38,'U2.6','C12.1')
    j('GAIN20',.27,'U2.8','R7.1')
    t(G,.45,'C12.2',v(G,53.73,30.))
    j(G,.35,'R7.2','C12.2',True)
    t('MUTE',.27,'U2.12',(58.85,34.275),(58,35.125),'TP6.1')
    j('MUTE',.27,'TP6.1','R14.2',True)
    t(P,.4,'R13.1',v(P,46,52.7))
    j('MUTE_CMD',.3,'R14.1','R13.2')
    j('MUTE_CMD',.3,'R13.2','J5.1',True)


def inputs(c):
    t,j,v=c.path,c.jog,c.via
    t('FX_LV_GAIN_OUT',.36,'J1.1','C1.1')
    t('ACIN',.30,'C1.2','R3.1')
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
    t('LP_IN',.26,'R6.2',(29.64,30.825),(30.45,31.635),'U1.3')
    t('LP_IN',.26,(30.45,31.635),'C7.1','C8.1')
    j('LP_IN',.26,'C8.1','C9.1')
    t('EQMID',.26,'U1.7','U1.6',(36.68,31.635),(36,32.315),'TP1.1')
    t('EQMID',.28,'TP1.1',(34,42),(30.625,42),'C9.2')
    j('EQMID',.26,'C9.2','C8.2',True)
    t('EQMID',.26,'C8.2','C7.2')
    j('EQMID',.26,'R4.2','C7.2')
    t('MID_RAW',.27,'U1.5',(40.25,32.905),(41,33.655),(41,40.325),'R1.2','R2.1')
    j('MID_RAW',.27,'R2.1','C2.1')
    t(G,.52,'U1.4',v(G,33.525,34.27))
    t(P,.43,'R1.1',v(P,39.5,37.32))
    t(G,.43,'R2.2',v(G,39.5,45.92))
    t(G,.44,'TP3.1',v(G,14.55,36))
    j(P,.55,'C3.1','U1.8')
    t(P,.52,'C3.1',v(P,38.65,24.96))
    t(G,.52,'C3.2',v(G,40.55,24.96))
    for name,pin,cap,n,y in [('LINP','U2.10','C10.2',53,32.975),('LINN','U2.11','C11.2',53,33.625)]:
        j(name,.29,cap,(n,y))
        t(name,.29,(n,y),pin)
