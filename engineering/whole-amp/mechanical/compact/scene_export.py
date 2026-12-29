"""Reduce current native solids to a local, read-only engineering preview."""
import argparse,json
import FreeCAD as App
from cad import FILE,RECEIPT
from sources import E,HERE,read,digest
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def colors():
    with ZipFile(FILE) as z:
        tree=ET.fromstring(z.read('GuiDocument.xml'))
        return {n.get('name'):'#%06x'%(int(n.find("Properties/Property[@name='ShapeColor']/PropertyColor").get('value'))>>8)
                for n in tree.findall('ViewProviderData/ViewProvider')}

def encode(item,shade):
    shape=item.Shape
    vertices,triangles=shape.tessellate(.18,False)
    assert len(vertices)>3 and len(triangles)>3
    # Round for the reader only. Never use this mesh for clearance calculations.
    xyz=[round(x,3) for vertex in vertices for x in vertex]
    faces=[n for t in triangles for n in t]
    return [item.FitGroup,item.Label.split(' · ',1)[1],shade,xyz,faces]


def model():
    assert read(RECEIPT)['sha256']==digest(FILE)
    styles=colors()
    doc=App.openDocument(str(FILE))
    try:
        doc.recompute()
        visuals=[encode(item,styles[item.Name]) for item in doc.Objects
                 if hasattr(item,'FitGroup') and item.GaugeVisible]
    finally:
        App.closeDocument(doc.Name)
    cfg=read(HERE/'layout.json')
    fit=read(E/'fit.json')
    assert len(visuals)==read(RECEIPT)['visible']
    return dict(native=digest(FILE),size=fit['shell'],parts=cfg['assemblies'],draw=visuals,
                paths=fit['service']['sequence'],locations=fit['near'],speaker=cfg['speaker']['axis'])


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable Python checks')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save',action='store_true')
    arg=parser.parse_args()
    data=model()
    js='window.renegadeModel='+json.dumps(data,allow_nan=False,ensure_ascii=False,separators=(',',':'))+';\n'
    file=E/'scene.js'
    if arg.save:file.write_text(js)
    assert file.read_text()==js
    print(len(data['draw']),sum(len(t[4])//3 for t in data['draw']),len(js))
