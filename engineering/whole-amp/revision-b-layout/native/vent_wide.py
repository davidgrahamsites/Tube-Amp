"""Try a wider Main copper window while keeping each vent centered and Ø4 mm."""
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
import sys
import re
import vent_cut as cut
import vent_build as base
from vent_build import sha,read,E,cli,dump

FILL=3.65
MOVE={'C14':(210.6,56.9,210.6,56.6,90),'C16':(202.1,29.2,202.1,28.3,90),
      'R23':(217.32,32.9,216.42,32.0,180),'R144':(215.1,29.59,215.1,28.69,90)}


def shift(text):
    for ref,(x,y,a,b,angle)in MOVE.items():
        old=f'(at {cut.coord((x,y))} {angle})'
        new=f'(at {cut.coord((a,b))} {angle})'
        assert text.count(old)==1,(ref,old)
        position=text.index(old)
        assert f'(property "Reference" "{ref}"' in text[position:position+1100]
        text=text.replace(old,new)
    return text


def trace(text,net,layer,src,nodes):
    old=f'(start {cut.coord(src[0])})\n\t\t(end {cut.coord(src[1])})'
    assert text.count(old)==1,(net,src)
    start=text.rindex('\t(segment\n',0,text.index(old))
    end=text.index('\n\t)\n',start)+4
    record=text[start:end]
    width=.8 if net=='COIL_CH' else .3
    assert f'(net "{net}")'in record and f'(layer "{layer}")'in record and f'(width {width})'in record
    mark=re.search(r'\(uuid "([^"]+)"\)',record)[1]
    result=[]
    for j,(a,b) in enumerate(zip(nodes,nodes[1:])):
        dx,dy=(abs(round(v-w,6))for v,w in zip(a,b))
        assert a!=b and (not dx or not dy or dx==dy),(net,a,b)
        row=record.replace(old,f'(start {cut.coord(a)})\n\t\t(end {cut.coord(b)})')
        if j:row=row.replace(mark,cut.name(mark+'-wide-'+str(j)))
        result.append(row)
    return text[:start]+''.join(result)+text[end:]


def board(text):
    with patch.object(cut,'FILL_RADIUS',FILL):
        s=shift(cut.board(text))
    for net,layer,points in [
      ('DR_FEED','F.Cu',[
        ((220.5,41.85),(220.5,36.),[(220.5,41.85),(220.5,36.0)]),
        ((220.5,36.),(217.35,32.85),[(220.5,36.0),(216.45,31.95)]),
        ((217.35,32.85),(220.5,29.7),[(216.45,31.95),(218.7,29.7),(220.5,29.7)]),
        ((215.1,29.55),(215.1,29.7),[(215.1,28.65),(215.1,30.6)]),
        ((215.1,29.7),(217.8,32.4),[(215.1,30.6),(216.45,31.95)])]),
      ('DR_TONE','F.Cu',[
        ((202.05,36.45),(202.05,32.85),[(202.05,36.45),(202.05,32.85),(201.15,31.95)]),
        ((202.05,32.85),(202.05,29.25),[(201.15,31.95),(201.15,29.25),(202.05,28.35)])]),
      ('DR_BASS_TOP','In2.Cu',[
        ((202.05,15.75),(202.05,19.2),[(202.05,15.75),(202.05,18.3)])]),
      ('DR_K3','F.Cu',[
        ((217.65,59.85),(214.65,56.85),[(217.65,59.85),(214.35,56.55)]),
        ((214.65,56.85),(210.6,56.85),[(214.35,56.55),(210.6,56.55)])]),
      ('GND','In1.Cu',[
        ((210.6,36.9),(210.6,42.9),[(210.6,36.6),(210.6,42.9)]),
        ((215.1,11.85),(217.05,11.85),[(215.1,10.95),(216.,11.85),(217.05,11.85)])]),
      ('DR_BASS_BOTTOM','In2.Cu',[
        ((195.15,17.85),(195.15,39.9),[(195.15,17.85),(195.15,27),(194.55,27.6),
                                     (194.55,36.9),(195.15,37.5),(195.15,39.9)])]),
      ('DR_TREBLE_TOP','F.Cu',[
        ((173.25,16.05),(218.85,16.05),[(173.25,16.05),(199.2,16.05),(199.45,15.8),
                                       (206.1,15.8),(206.35,16.05),(218.85,16.05)])]),
      ('COIL_CH','F.Cu',[
        ((217.95,17.55),(201.45,17.55),[(217.95,17.55),(206.55,17.55),(205.65,16.65),(200.25,16.65)]),
        ((201.45,17.55),(199.35,19.65),[(200.25,16.65),(197.25,19.65)]),
        ((199.35,19.65),(131.699999,19.65),[(197.25,19.65),(131.699999,19.65)])])]:
        for a,b,nodes in points:s=trace(s,net,layer,(a,b),nodes)
    return s


def run(folder):
    f=folder/'wider'
    f.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=f)as here:
        p=Path(here)
        src=base.project(p)
        before=sha(src)
        src.write_text(board(src.read_text()))
        stamp=sha(src)
        result=base.native(p,src)
        q=dict(before=stamp,pcb=sha(src),feed=before,checks=result,fill_radius_mm=FILL,diameter_mm=cut.DIAMETER,
             moves=MOVE,centers=cut.CENTERS,drive=sha(src.with_name(base.film.SHEET)),
             kicad=cli('version').strip(),inputs={**base.inputs(),Path(__file__).name:sha(Path(__file__))},
             release=False,hardware_verified=False)
        src.replace(f/'main-wide.kicad_pcb')
        dump(f/'main-wide.json',q)
        print('vent_wide.py',q['pcb'],result,flush=True)


if __name__=='__main__':run(Path(sys.argv[1]).resolve())
