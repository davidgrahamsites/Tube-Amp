"""Write one editable FreeCAD concept. Validate the closed file before replacing it."""
import argparse,tempfile
from pathlib import Path
import FreeCAD as App
from sources import HERE,E,read,inputs,digest
from assembly import arrange
from check import save
import cad_scene,cad_style,cad_verify

FILE=E/'Renegade-383.FCStd'
RECEIPT=E/'model.json'


def inspect(filename,plan,harness):
    out=cad_verify.check(filename,plan,harness)
    return dict(out,sha256=digest(filename),inputs=digest(E/'fit.json'),
                sources={k:digest(HERE/k) for k in ('cad.py','cad_scene.py','cad_geometry.py',
                                                  'cad_style.py','cad_verify.py')})


def main(write):
    cfg=read(HERE/'layout.json')
    harness=read(HERE/'trunks.json')
    report=read(E/'fit.json')
    for name,h in report['design'].items():
        assert digest(HERE/name)==h
    plan=arrange(cfg,inputs())
    if write:
        with tempfile.TemporaryDirectory(dir=E)as folder:
            temp=Path(folder)/FILE.name
            doc=App.newDocument('Renegade383')
            try:
                doc.Label='Renegade 383 mm • fit study'
                doc.Comment='Concept. Do not drill or order. X right. CAD Y runs toward the baffle. Z up.'
                assembly=cad_scene.build(doc,plan,cfg,report,harness)
                doc.saveAs(str(temp))
            finally:
                App.closeDocument(doc.Name)
            cad_style.apply(temp,assembly.styles)
            good=inspect(temp,plan,harness)
            temp.replace(FILE)
            save(RECEIPT,good,True)
    out=inspect(FILE,plan,harness)
    save(RECEIPT,out,False)
    print(out['visible'],out['gauges'],out['groups'],out['checks'])


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable Python checks')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save',action='store_true')
    main(parser.parse_args().save)
