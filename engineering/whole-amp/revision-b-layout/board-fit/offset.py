"""Draw the corrected Reverb face and the Main lid clash from the published inputs."""
from math import isclose
import sys
import draw as d
import native as n


def side():
    m=n.read(n.D/'lid.json')
    prior=n.read(n.D/'review.json')['plug_trial']
    tr=m['side']['3.9']
    old=m['side']['7.7']
    u,v,b=tr['shell']['origin']
    _,depth,h=n.read(n.SHELL)['outer_xyz']
    rr=tr['plugs']
    assert rr['JR1']['z']==rr['JR5']['z']and rr['JR1']['axis']==[0,1]
    assert prior['shell']['origin'][:2]==[u,v] and isclose(rr['JR1']['z'][1]-rr['JR1']['z'][0],15.)
    s=d.Sheet('Offset plug trial at 3.90 above the tray bottom',
        'Reverb uses positive v toward the roof. The screw faces the long side of the plug. The same plugs on Main cross the roof. All dimensions in millimeters.',
        (-6,-18,245,134),1470)
    s.txt(0,-10,'04   /   REVERB AT THE LOWER POSITION',d.WHITE,3.45,bold=1)
    s.txt(146,-10,'MAIN   /   SEATED TRIAL',d.WHITE,3.45,bold=1)
    s.txt(0,-4.5,'Corrected direction    ·    +Y rearward    ·    +Z upward    ·    mm',d.LIT,2.45)
    s.txt(146,-4.5,'Enlargement    ·    8.30 insertion overlap',d.LIT,2.45)
    s.rect(0,0,depth,h,d.WHITE,d.TRAY,.33)
    s.rect(2,2,depth-2,h-2,d.LIT,d.BG,.24)
    s.rect(v,h-b-72,v+100,h-b,d.VIOLET,'#211b37',.36)
    for key,body in prior['front_boxes'].items():
        x,y,X,Y=body
        s.rect(v+x,h-b-Y,v+X,h-b-y,'#86799e','#332d4e',.15)
    for key,q in tr['post'].items():
        _,y,z=q['tray']
        s.circle(y,h-z,3.45,d.WHITE,d.FILL,.25)
        s.circle(y,h-z,1.60,d.LIT,d.BG,.20)
        s.txt(y-9 if y<50 else y+9,h-z+.85,key,d.WHITE,2.3,'middle',1)
    for key,c in rr.items():
        _,x,_,X=prior['plugs'][key]['xy']
        y,Y=c['z']
        s.rect(x,h-Y,X,h-y,d.VIOLET,'#432e64',.30)
        if 'pin_y'in c:
            z=b+66.
            s.path([(x,h-z),(X,h-z)],d.WHITE,.14,'none','1 .6')
            for point in c['pin_y'].values():s.circle(point,h-z,.56,d.WHITE,d.WHITE,.1)
            s.txt((x+X)/2,h-z-4,key,d.WHITE,2.3,'middle',1)
        else:s.txt((x+X)/2,h-(y+Y)/2+.8,key,d.WHITE,2.15,'middle',1)
    s.path([(20,h-64.4),(68,h-64.4)],d.MAIN,.46,'none','1.6 .8')
    s.txt(69,h-64.4+.8,'Main top at Z 64.40',d.MAIN,2.45,bold=1)
    s.txt(67,7,'Screw side toward roof',d.WHITE,2.5,bold=1)
    s.path([(65,6),(62,6),(60.8,4.4)],d.VIOLET,.25)
    s.rect(66,12.5,99,17.25,d.BG,d.BG,.1)
    s.rect(68,17.85,105,22.4,d.BG,d.BG,.1)
    s.txt(67,15.9,'Pin row at Z 69.90',d.WHITE,2.5,bold=1)
    s.path([(65,15.1),(60.8,15.1)],d.LIT,.28)
    s.dim(134,2,134,83,1.2)
    s.rect(132,39,137,46,d.BG,d.BG)
    s.txt(134,43.5,'81',d.WHITE,2.6,'middle',1)
    s.txt(0,92.4,'Both 15 mm housings span Z 66.20–81.20.',d.WHITE,2.7,bold=1)
    s.txt(0,98,'At Z 7.70 the offset boxes reach Z '+d.f(old['plugs']['JR1']['z'][1])+', 2.00 above the inside roof.',d.RED,2.48)
    s.txt(0,103.6,'H1 and H2 are at Z 8.90. H3 and H4 are at Z 70.90.',d.LIT,2.48)
    s.txt(0,109.2,'JR3 leaves 2.05 to the floor. Keep the wire turn horizontal.',d.LIT,2.48)
    # Enlarged section. Fixed outline widths only. The latch profile is not modeled.
    z0=77.
    scale=2.65
    at=lambda z:z0-scale*z
    x=164.
    head=m['stacks']['header'];available=m['stacks']['available'];full=m['stacks']['flush']
    lo=m['measurements']['short_side'];hi=15-lo
    s.rect(146,at(available+2),231,at(available),d.RED,'#442737',.28)
    s.rect(146,at(0),231,at(-1.60),d.MAIN,d.FILL,.43)
    s.rect(x-3.8*scale,at(head),x+4.8*scale,at(0),d.POWER,'#493122',.33)
    s.rect(x-lo*scale,at(full),x+hi*scale,at(head),d.VIOLET,'#3a2f56',.33)
    s.rect(x-lo*scale,at(full),x+hi*scale,at(available),d.RED,'#692b3d',.36)
    s.path([(x,at(full)),(x,at(0))],d.WHITE,.25,'none','1 .85')
    s.txt(176,at(available)-1.7,'Lid conflict',d.WHITE,2.55,'middle',1)
    s.txt(179,at(14.5),'Plug',d.WHITE,2.7,'middle',1)
    s.txt(169,at(5.7),'12',d.POWER,2.65,'middle',1)
    s.txt(206,at(0)-2,'Main Z 64.40',d.MAIN,2.55,'middle',1)
    s.dim(197,at(full),197,at(available),1.1)
    s.txt(200,at(available)-6.5,'3.30 over',d.RED,2.6,bold=1)
    s.dim(197,at(available),197,at(0),1.3)
    s.txt(200,at(8.8),'18.60 free',d.LIT,2.6)
    s.dim(x-lo*scale,14,x,14,1.25)
    s.dim(x,14,x+hi*scale,14,1.25)
    for xx in (x-lo*scale,x,x+hi*scale):s.path([(xx,12.6),(xx,at(full))],d.LIT,.19)
    s.txt(x-lo*scale/2,11.5,'3.70',d.WHITE,2.45,'middle',1)
    s.txt(x+hi*scale/2,11.5,'11.30',d.WHITE,2.45,'middle',1)
    s.txt(146,92.4,'21.90 seated above Main.',d.WHITE,2.7,bold=1)
    s.txt(146,98,'The wire exits above the plug.',d.LIT,2.48)
    s.txt(146,103.6,'The dashed axis marks the pins.',d.LIT,2.48)
    s.txt(146,109.2,'Estimated split. Verify the real datum.',d.VIOLET,2.48,bold=1)
    return s.result()


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertion checks.')
    assert sys.argv[1:]in ([],['--write'])
    target=n.D/'offset.svg'
    output=side()
    if sys.argv[1:]:target.write_text(output)
    assert target.read_text()==output
    print(target.name,n.sha(target)[:16])
