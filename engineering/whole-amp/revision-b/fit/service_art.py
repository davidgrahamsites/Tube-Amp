"""Show the axial gate and radial limit separately. No hole coordinates."""
from cabinet_art import start,save,rect,label,line,INK,SLATE,AMBER,RED,TEAL
from cabinet_data import E
import json


def picture(q):
    r=start('PowerControl H5','Two side views compare the measured bit projection with a longer, smaller shaft. The lower line checks the turn radius.',640,358)
    r+=[label(18,25,'PowerControl H5   /   Bit reach and radius',15,INK,True),
        label(18,43,'Measured drill on the left. Check the actual screw and bit before use.',10.5,SLATE)]
    for cx,l,title in ((147,28,'28 mm exposed'),(443,50,'50 mm trial')):
        base=240
        scale=2.45
        bottom=base-l*scale
        left=cx-23.25*scale
        width=46.5*scale
        right=cx+5.575*scale
        r+=[label(cx,70,title,12,INK,True,'middle'),
            rect(cx-100,base,215,6,'#cedce9',SLATE),
            rect(right,base-42*scale,26*scale,42*scale,'#d8f3f3',TEAL),
            rect(cx-5.51,bottom,11.02,base-bottom,'#becfe1',INK),
            rect(left,84,width,bottom-84,'#d6e4f3',SLATE,.93),
            line(cx,78,cx,259,SLATE,'3 3',.8),
            label(cx-2,101,'Chuck',10,INK,True,'middle'),
            label(cx+44,218,'C25',11,TEAL,True,'middle'),
            label(cx+44,232,'42 mm',9,TEAL,False,'middle')]
        if l==28:
            r+=[rect(right,base-42*scale,cx+23.25*scale-right,14*scale,'#ffcebf',RED),
                label(cx+36,158,'14',11,RED,True,'middle'),
                label(cx,270,'Interference at C25 and C26',10.5,RED,True,'middle')]
        else:
            r+=[line(cx+87,bottom,cx+87,base-42*scale,TEAL),
                line(cx+82,bottom,cx+92,bottom,TEAL),line(cx+82,base-42*scale,cx+92,base-42*scale,TEAL),
                label(cx+96,131,'8',10,TEAL,True),label(cx,270,'Allow for the screw recess and tilt',10.5,TEAL,True,'middle')]
    a=q['boards']['PowerControl']['holes']['H5']['front']['closest']['mm']
    b=q['boards']['PowerControl']['holes']['H5']['film']['distance']
    r+=[line(18,286,622,286,'#b8c9d9'),
        label(18,306,'4.5 mm shaft plus 2 mm allowance',11,INK,True),
        label(18,325,f'Axis to case    {b:.3f} mm',11,SLATE),
        label(222,325,f'Axis to courtyard    {a:.3f} mm',11,SLATE),
        label(452,325,f'Left    {a-4.25:.3f} mm',11,RED,True),
        label(18,345,'Use the 28 mm figure for the axial check only. The original bit diameter is unknown.',9.8,SLATE)]
    save('driver-projection',r)


if __name__=='__main__':picture(json.loads((E/'service.json').read_text()))
