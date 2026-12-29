"""Make native hierarchical connector sheets from the verified wire schedule."""
import re
from uuid import uuid5, NAMESPACE_URL
from paths import R, NAMES, CAD
from interfaces import WIRE


def uid(key):
    return str(uuid5(NAMESPACE_URL,'renegade/electric/B1/'+key))


def symbol_defs():
    definitions={}
    for board in NAMES:
        for f in sorted((R/'cad'/board).glob('*.kicad_sch')):
            for s in f.read_text().splitlines():
                t=re.match(r'^\(symbol "Connector_Generic:Conn_01x0(\d)"',s)
                if t:
                    definitions[int(t[1])]=s
    return definitions


def mm(x):
    return f'{x:.4f}'.rstrip('0').rstrip('.') or '0'


def effects(h=1.27,place='left',bold=False,hidden=False):
    b='(bold yes)' if bold else ''
    hide='(hide yes)' if hidden else ''
    return f'(effects (font (size {h} {h}) {b}) (justify {place}) {hide})'


def title(key,txt,x,y,h=1.45,b=False):
    return f'(text "{txt}" (exclude_from_sim no) (at {mm(x)} {mm(y)} 0) {effects(h,bold=b)} (uuid {uid(key)}))'


def sheet_ref(board,root,title_text,page,name,x,y):
    tag=NAMES[board]
    k=uid(board+name)
    text=f'{page}    {title_text}'
    ref=title(board+name+'heading','Compare each pin number with the wire list.',x,y+6.35,1.24)
    return ref+'\n'+f'(sheet (at {mm(x)} {mm(y)}) (size 120.65 12.7) (stroke (width 0.254) (type default)) (fill (color 0 0 0 0)) (uuid {k}) '+\
        f'(property "Sheetname" "{text}" (at {mm(x)} {mm(y-2.286)} 0) {effects(1.43)})'+\
        f'(property "Sheetfile" "{name}" (at {mm(x)} {mm(y+15.24)} 0) {effects(1.02)})'+\
        f'(instances (project "{tag}" (path "/{root}" (page "{page}")))))'


def connector(tag,root,parent,ref,c,x,y,definition):
    n=len(c['nets'])
    z=f'Connector_Generic:Conn_01x{n:02d}'
    pins=re.findall(r'\(pin passive line \(at (-?[\d.]+) (-?[\d.]+) 0\)',definition)
    assert len(pins)==n and all(float(dx)==-5.08 for dx,_ in pins)
    base=uid(ref)
    # Mirror about Y instead of rotating, so pin 1 stays at the top.
    center=y+float(pins[0][1])
    name=c['key']
    part=WIRE['families'][c['type']][1].split()[0]
    field=lambda field,val,xx,yy,sz,hide=False: f'(property "{field}" "{val}" (at {mm(xx)} {mm(yy)} 0) {effects(sz,hidden=hide)})'
    s=f'(symbol (lib_id "{z}") (at {mm(x)} {mm(center)} 0) (mirror y) (unit 1) (in_bom yes) (on_board yes) (dnp no) (uuid {base})'
    s+=field('Reference',ref,x-3.81,y-10.16,1.5)
    s+=field('Value',name,x-3.81,y-6.35,1.33)
    s+=field('Footprint',c['package'],x,center,1.2,True)
    s+=field('Datasheet','',x,center,1.2,True)
    s+=''.join(f'(pin "{i+1}" (uuid {uid(ref+str(i)+"/pin")}))' for i in range(n))
    s+=f'(instances (project "{tag}" (path "/{root}/{parent}" (reference "{ref}") (unit 1)))))'
    lines=[s,title(ref+'-mpn',part,x-3.81,y+18.8,1.2)]
    for i,(net,(_,dy)) in enumerate(zip(c['nets'],pins)):
        k=uid(ref+'-contact-'+str(i))
        at=mm(x+5.08)+' '+mm(center-float(dy))
        if net=='-':
            lines.append(f'(no_connect (at {at}) (uuid {k}))')
        else:
            lines.append(f'(global_label "{net}" (shape passive) (at {at} 0) {effects(1.04)} (uuid {k}))')
    return lines


def append(board,source,groups):
    if not groups:return source
    defs=symbol_defs()
    root=re.search(r'^\(uuid ([^\)]+)\)',source,re.M)[1]
    tag=NAMES[board]
    pages=([('Valve and signal headers',10),('Panel control headers',9)] if board=='main' else
           [('Supply and control headers',12)])
    contacts=list(groups.items())
    i=0
    for j,(title_text,count) in enumerate(pages):
        page=18+j if board=='main' else 26
        sub=f'{page-1:02d}_headers.kicad_sch'
        parent=uid(board+sub)
        x,y=[(151.13,191.77),(281.94,191.77)][j] if board=='main' else (20.32,254.)
        key=board+sub
        part=contacts[i:i+count]
        i+=count
        body=['(kicad_sch (version 20250114) (generator "renegade_headers")',f'(uuid {uid(key+"/child")}) (paper "A4")',
              f'(title_block (title "{title_text}") (date "2026-12-26") (rev "B1") (company "Renegade  /  Electric") (comment 1 "Engineering review. Do not build or power."))',
              '(lib_symbols',*[defs[k] for k in sorted({len(c['nets']) for _,c in part})],')',
              title(key+'title',f'{page}    /    {title_text}',15.24,17.78,2.2,True),
              title(key+'desc','Use the header pin numbers. Check the plug side separately. Keep all unused positions empty.',15.24,25.4,1.32)]
        for t,(ref,c) in enumerate(part):
            xx=20.32+t%4*66.04
            yy=44.45+t//4*45.72
            body.extend(connector(tag,root,parent,ref,c,xx,yy,defs[len(c['nets'])]))
        note='Keep the damper pair at the transformer. Use M-fb for feedback only.' if board=='main' and j==0 else \
             'Keep cavity 4 empty. Check the shaft view of RV7 before wiring.' if board=='main' else \
             'Keep R234 on the chassis. Do not bypass the protective contacts.'
        body.extend([title(key+'warn',note,15.24,167.64,1.3,True),')'])
        (CAD/board/sub).write_text('\n'.join(body)+'\n')
        stub=sheet_ref(board,root,title_text,page,sub,x,y)
        source=source.replace('(sheet_instances ',stub+'\n(sheet_instances ',1)
    assert i==len(groups)
    return source
