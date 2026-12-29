"""Five editable A4 sheets. Draw exact hole centers and local access bounds in millimeters."""
from pptx import Presentation
from pptx.util import Mm,Pt
from pptx.enum.shapes import MSO_SHAPE,MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from pptx.dml.color import RGBColor
from reconcile import *
from tempfile import TemporaryDirectory
from math import isclose
TARGET=D/'mount-check.pptx'
INK='102E42'; STAMP='AD3624'; BLUE='165EB0'; MUTED='41566B'
def ink(s):return RGBColor.from_string(s)
def mm(x):return round(x*36000)
def label(page,x,y,w,h,words,size=11,color=INK,bold=False,right=False):
    t=page.shapes.add_textbox(mm(x),mm(y),mm(w),mm(h))
    t.name=words[:50]
    ft=t.text_frame
    ft.word_wrap=False
    ft.auto_size=None
    ft.margin_top=ft.margin_bottom=ft.margin_right=ft.margin_left=0
    ft.vertical_anchor=MSO_ANCHOR.MIDDLE
    p=ft.paragraphs[0];p.alignment=PP_ALIGN.RIGHT if right else PP_ALIGN.LEFT
    r=p.add_run();r.text=words;r.font.name='Arial';r.font.size=Pt(size);r.font.bold=bold;r.font.color.rgb=ink(color)
def line(p,x,y,a,b,c=INK,t=.65,name='Outline'):
    z=p.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,mm(x),mm(y),mm(a),mm(b))
    z.name=name;z.shadow.inherit=False;z.line.color.rgb=ink(c);z.line.width=Pt(t)
def circle(p,x,y,d,c,title,t=.6):
    z=p.shapes.add_shape(MSO_SHAPE.OVAL,mm(x-d/2),mm(y-d/2),mm(d),mm(d))
    z.name=title;z.shadow.inherit=False;z.fill.background();z.line.color.rgb=ink(c);z.line.width=Pt(t)
def cross(p,x,y,c,r):
    line(p,x-r,y,x+r,y,c,.45,'Center');line(p,x,y-r,x,y+r,c,.45,'Center')
def scales(p):
    line(p,181,177,281,177,INK,.65,'X 100 mm')
    line(p,284,47,284,147,INK,.65,'Y 100 mm')
    for j in range(11):
        amt=2.4 if j%5==0 else 1.3
        x=181+j*10;y=47+j*10
        line(p,x,177-amt,x,177+amt);line(p,284-amt,y,284+amt,y)
    label(p,181,180,100,6,'X and Y checks     100 mm each',11,INK,True,True)
def pages():
    profiles=read(E/'profiles.json');holes=table(E/'tool.csv')
    names={'power':'Power and Control','main':'Main','reverb':'Reverb'}
    for n,(key,a,b)in enumerate([('power',0,249),('power',149,398),('main',0,249),('main',149,398),('reverb',0,100)],1):
        yield n,key,a,b,names[key],profiles[key],[r for r in holes if r['board']==key and a<=float(r['x_mm'])<=b]
def make(path):
    p=Presentation()
    p.slide_width=mm(297);p.slide_height=mm(210)
    p.core_properties.title='Renegade • Fitted B1 mounting check on A4'
    for n,key,a,b,title,rec,holes in pages():
        pg=p.slides.add_slide(p.slide_layouts[6])
        half=('Right' if a else 'Left') if key!='reverb' else 'Full board'
        label(pg,13,8,200,10,title+'   /   '+half,21,INK,True)
        label(pg,13,19,220,7,f'RENEGADE    •    B1    /    Board front    /    X = {a} to {b} mm    /    {rec["hash"][:12]}',10,MUTED)
        label(pg,210,9,73,8,'FIT ONLY    /    DO NOT DRILL',12,STAMP,True,True)
        label(pg,218,19,65,6,'A4    /    1 to 1    /    '+str(n)+' of 5',10,INK,False,True)
        ox=23-a;oy=36
        edge=rec['outline_mm']
        for (x,y),(u,v)in zip(edge,edge[1:]):
            if max(x,u)<a or min(x,u)>b:continue
            assert y==v or (a<=x<=b and a<=u<=b)
            line(pg,ox+min(b,max(x,a)),oy+y,ox+min(b,max(u,a)),oy+v)
        if key!='reverb':
            for dy,tag in [(16,'A'),(88,'B')]:
                x=ox+199;y=oy+dy
                cross(pg,x,y,BLUE,4);circle(pg,x,y,5,BLUE,'Registration '+tag)
                label(pg,x+6,y-3,31,6,'Align '+tag,10,BLUE,True)
        for row in holes:
            x=ox+float(row['x_mm']);y=oy+float(row['y_mm']);ref=row['hole']
            circle(pg,x,y,3.2,INK,'Hole '+ref,.85)
            circle(pg,x,y,6.9,STAMP,'Support '+ref,.55)
            cross(pg,x,y,INK,2.3)
            right=x>220 or ref=='H6' or (key=='reverb' and x>100)
            tx=x-56 if right else x+6
            ty=y-3
            label(pg,tx,ty,50,6,ref+'    '+format(float(row['radial_room_mm']),'.2f')+' mm',10,INK,True,right)
        if key=='reverb':
            label(pg,140,43,130,8,'Check each center',16,INK,True)
            for j,r in enumerate(holes):
                label(pg,140,56+9*j,135,7,f'{r["hole"]}     X {float(r["x_mm"]):.3f} mm     Y {float(r["y_mm"]):.3f} mm     Near {r["nearest_courtyard"]}',11)
            label(pg,140,97,136,7,'Measure from the board’s upper left corner.',11,MUTED)
        label(pg,15,166,258,6,'Black circles mark 3.20 mm holes. Red circles show the 6.90 mm support trial. Each label gives the radius to the nearest part clearance box.',10,INK)
        label(pg,15,175,162,6,'Print at 100% on A4 landscape. Turn off scaling. Verify both rulers.',11,INK,True)
        note='Align A and B on both sheets. Keep the board front facing you.' if key!='reverb' else 'Check the tool approach with the plug and wire path clear.'
        label(pg,15,182,164,6,note,10,BLUE,True)
        label(pg,15,191,257,6,'Board coordinates only. Internal cutouts and cabinet features are omitted. Confirm tool size, hardware and installed clearance separately.',10,MUTED)
        scales(pg)
    p.save(path)
def inspect(path):
    p=Presentation(path)
    assert p.slide_width==mm(297)and p.slide_height==mm(210)and len(p.slides)==5
    count=0
    for pg,(n,key,a,b,title,rec,holes) in zip(p.slides,pages(),strict=True):
        for s in pg.shapes:
            assert min(s.left,s.top)>=0 and s.left+s.width<=p.slide_width and s.top+s.height<=p.slide_height,s.name
        d={s.name:s for s in pg.shapes}
        assert d['X 100 mm'].width==d['Y 100 mm'].height==mm(100)
        for h in holes:
            s=d['Hole '+h['hole']]
            assert s.width==s.height==mm(3.2)
            assert abs((s.left+s.width/2)/36000-(23-a)-float(h['x_mm']))<.00002
            assert abs((s.top+s.height/2)/36000-36-float(h['y_mm']))<.00002
            count+=1
        if key!='reverb':
            for k in 'AB':
                s=d['Registration '+k];assert s.left+s.width/2==mm(23-a+199)
    assert count==14
    print('templates.py',len(p.slides),'A4 pages',count,'mounts and 10 scale bars verified')
if __name__=='__main__':
    assert __debug__ and sys.argv[1:]in (['--make'],['--check'])
    if sys.argv[1]=='--make':
        with TemporaryDirectory()as temp:
            path=Path(temp)/TARGET.name;make(path);inspect(path);shutil.copyfile(path,TARGET)
    inspect(TARGET)
