"""Render native KiCad SVG vector pages for full-sheet and detail review. No PDF stage."""
from pathlib import Path
import re,sys
import resvg_py

def draw(file,out,width,clip=None):
    doc=file.read_text()
    if clip:
        x,y,w,h=clip
        doc=re.sub(r'width="[^"]+mm" height="[^"]+mm" viewBox="[^"]+"',
            f'width="{w}mm" height="{h}mm" viewBox="{x} {y} {w} {h}"',doc,count=1)
    data=resvg_py.svg_to_bytes(svg_string=doc,dpi=96.,width=width,skip_system_fonts=True,background='#fff')
    assert data[:4]==b'\x89PNG'
    out.write_bytes(data)


def views(home,details):
    folder=home/'pages'
    pages=sorted(folder.glob('T05_Return*.svg'),key=lambda p:(p.stem!='T05_Return',p.name))
    assert len(pages)==5
    if not details:
        for i,p in enumerate(pages,1):draw(p,folder/f'page-{i}.png',1280)
    for item in details:
        i,name,w,*rect=item.split(':')
        draw(pages[int(i)-1],folder/f'{name}.png',int(w),list(map(float,rect))or None)

if __name__=='__main__':
    views(Path(sys.argv[1]),sys.argv[2:])
