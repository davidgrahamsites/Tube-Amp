"""Attach native FreeCAD display preferences without starting a graphics process."""
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZIP_DEFLATED
from math import sin,cos,acos

PALETTE=dict(frame='B9C7D7',steel='889BB4',audio='1C6FA1',power='BF633B',tube='DA8C43',
             socket='68454A',heat='B74F3C',board='146A77',contact='EBB482',relay='674F89',
             guard='9FAFC2',detail='334760',motor='345066',wire='DB6B35',returnwire='368DA8',
             control='5167A3',panel='23374E',accent='F6AF4C',aluminum='C5D5DC',hint='91BFCB')


def color(key):
    return str(int(PALETTE[key],16)<<8)

def camera():
    # Aim at the cabinet from the open rear, above and to the right.
    az,tilt=.32,1.33
    x,y,z=sin(tilt)*sin(az),-sin(tilt)*cos(az),cos(tilt)
    p=[v*900+off for v,off in zip((x,y,z),(233.5,-77.5,191.5))]
    a,b=az/2,tilt/2
    w=cos(a)*cos(b)
    axis=[t/(1-w*w)**.5 for t in (cos(a)*sin(b),sin(a)*sin(b),sin(a)*cos(b))]
    pos=' '.join(map(str,p))
    orient=' '.join(map(str,axis+[2*acos(w)]))
    return f'OrthographicCamera {{\n position {pos}\n orientation {orient}\n nearDistance 200\n farDistance 1700\n focalDistance 900\n height 542\n}}\n'

def display(styles):
    root=ET.Element('Document',SchemaVersion='1',HasExpansion='1')
    ET.SubElement(root,'Expand',count='0')
    data=ET.SubElement(root,'ViewProviderData',Count=str(len(styles)))
    for obj,(shade,transparency,visible) in styles.items():
        view=ET.SubElement(data,'ViewProvider',name=obj,expanded='0')
        props=ET.SubElement(view,'Properties',Count='4',TransientCount='0')
        for field,kind,tag,val in [
            ('ShapeColor','Color','PropertyColor',color(shade)),
            ('LineColor','Color','PropertyColor',color('panel')),
            ('Transparency','Percent','Integer',str(transparency)),
            ('Visibility','Bool','Bool',str(visible).lower())]:
            n=ET.SubElement(props,'Property',name=field,type='App::Property'+kind,status='1')
            ET.SubElement(n,tag,value=val)
    ET.SubElement(root,'Camera',settings=camera())
    ET.indent(root)
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)


def apply(filename,styles):
    with ZipFile(filename,'a',compression=ZIP_DEFLATED) as z:
        assert 'GuiDocument.xml' not in z.namelist()
        z.writestr('GuiDocument.xml',display(styles))
    with ZipFile(filename)as z:
        assert z.testzip() is None
        view=ET.fromstring(z.read('GuiDocument.xml'))
        names={obj.get('name')for obj in view.findall('.//ViewProvider')}
        assert names==set(styles)
