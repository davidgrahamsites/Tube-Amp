"""Preserve the baseline low winding and bootstrap geometry upstream of the G feed."""
G="GND"
P="VP"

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
