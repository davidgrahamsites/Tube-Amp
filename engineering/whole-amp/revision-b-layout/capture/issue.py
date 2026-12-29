"""Stage complete electrical projects from Revision B. Preserve source circuits."""
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
import headers
from variants import register
import swap
from grooves import assign
from paths import R, CAD, NAMES, E, CUSTOM, sha, read, cli, dump, pcb, footprint
from interfaces import CONTACTS, EXTERNAL, markers, ports, parts, header
from patterns import ASSIGN, make


def transform(board,s,assignments,legacy,excluded):
    """Retain original paths and active circuit functions."""
    result=[]
    for line in s.splitlines():
        if line.startswith('(symbol (lib_id '):
            r=re.search(r'\(property "Reference" "([^"]+)"',line)[1]
            if r.startswith('#'):
                result.append(line)
                continue
            status='no' if r in excluded else 'yes'
            line=re.sub(r'\(on_board (yes|no)\)',f'(on_board {status})',line,count=1)
            if r in legacy:
                line=line.replace('(in_bom yes)','(in_bom no)')
            fp='' if r in excluded else assignments[r]
            line,k=re.subn(r'\(property "Footprint" "[^"]*"',f'(property "Footprint" "{fp}"',line,count=1)
            assert k==1,r
        elif line.startswith('(title_block'):
            line=line.replace('(rev "B")','(rev "B1")').replace('2026-12-25','2026-12-26').replace('Development','B1 layout')
        elif line.startswith('(text '):
            if re.search(r'Keep PCB layout|Keep layout paused|Leave PCB layout',line):
                line=re.sub(r'^\(text "[^"]*"', '(text "B1 layout study. Verify plugs, insulation, heat and fit before release."', line)
        result.append(line)
    return '\n'.join(result)+'\n'


def stage(board):
    src=R/'cad'/board
    dest=CAD/board
    dest.mkdir(exist_ok=True,parents=True)
    audit=read(R/'evidence'/(board+'-schematic.json'))
    assert all(sha(src/f)==h for f,h in audit['files'].items())
    before=parts(board)
    legacy=markers(board)
    excluded=legacy | EXTERNAL[board]
    added=ports(board)
    assignments={}
    for r,obj in before.items():
        if r in excluded:continue
        fp=obj['package']
        if r in CONTACTS and (not fp or CONTACTS[r]['type'].startswith('PH')):
            fp=header(CONTACTS[r]['type'])
        if r in ASSIGN[board]:fp=ASSIGN[board][r]
        assert fp,(board,r)
        assignments[r]=assign(r,fp)
    for r,c in added.items():
        assignments[r]=assign(r,header(c['type']))
        c['package']=assignments[r]
    for key in sorted(set(assignments.values())):footprint(key)
    tag=NAMES[board]
    for srcfile in sorted(src.glob('*.kicad_sch')):
        content=srcfile.read_text()
        s=transform(board,swap.convert(content) if board=='power' else content,assignments,legacy,excluded)
        if srcfile.stem==tag:s=headers.append(board,s,added)
        (dest/srcfile.name).write_text(s)
    for table in ['sym-lib-table','fp-lib-table']:
        doc=(src/table).read_text().replace('/../library/Renegade_B.', '/../../../revision-b/cad/library/Renegade_B.')
        if table=='fp-lib-table':
            doc=doc.rstrip()[:-1]+'  (lib (name "'+CUSTOM+'") (type "KiCad") (uri "$'+'{KIPRJMOD}/../library/'+CUSTOM+'.pretty") (options "") (descr "Renegade B1 review footprints"))\n)\n'
        (dest/table).write_text(doc)
    register(board,dest)
    if not pcb(board,'.kicad_pro').exists():
        pcb(board,'.kicad_pro').write_text((src/(tag+'.kicad_pro')).read_text())
    return before,excluded,added,assignments


def verify(board,plan,work):
    before,excluded,added,assignments=plan
    name=pcb(board,'.kicad_sch')
    report=work/(board+'-erc.json')
    xml=work/(board+'.xml')
    cli('sch','erc','--format','json','--severity-all','-o',report,name)
    erc=read(report)
    violations=[v for sheet in erc['sheets'] for v in sheet['violations']]
    if violations:
        print(board,'ERC',len(violations),violations[:1],flush=True)
    cli('sch','export','netlist','--format','kicadxml','-o',xml,name)
    tree=ET.parse(xml)
    nodes=tree.findall('nets/net')
    nets={}
    for n in nodes:
        for point in n.findall('node'):
            r=point.get('ref')
            key=point.get('pin')
            value=n.get('name')
            nets.setdefault(r,{})[key]=value if not value.startswith('unconnected-(') else ''
    rows={}
    refs=set()
    for sym in tree.findall('components/comp'):
        ref=sym.get('ref')
        assert ref not in refs,ref
        refs.add(ref)
        fp=sym.findtext('footprint','')
        if ref in before:
            part=before[ref]
            value,want=swap.expected(board,ref,part)
            assert sym.findtext('value')==value,ref
        else:
            want={str(i+1):net if net!='-' else '' for i,net in enumerate(added[ref]['nets'])}
        got=nets.get(ref,{})
        assert got==want,(board,ref,want,got)
        absent=bool(sym.findall("property[@name='exclude_from_board']"))
        assert absent==(ref in excluded),(board,ref,absent)
        if not absent:
            assert fp==assignments[ref],(ref,fp)
            rows[ref]=dict(value=sym.findtext('value'),footprint=fp,pins=got)
    assert refs==set(before)|set(added)
    assert set(rows)==set(assignments)
    print(board,len(before),'source circuit positions',len(added),'grouped connections',
          len(rows),'board footprints',sum(len(v['pins']) for v in rows.values()),'terminal assignments',flush=True)
    dump(E/(board+'-source.json'),dict(abstract=sorted(markers(board)),external=sorted(EXTERNAL[board]),
         original_symbols=len(before),original_pins=sum(len(q['pins']) for q in before.values()),
         headers=added,positions=rows,erc=violations,release=False,
         inputs={p.name:sha(p) for p in sorted(name.parent.glob('*.kicad_sch'))},
         packages={k:sha(footprint(k)) for k in sorted(set(assignments.values()))}))
    return not violations


if __name__=='__main__':
    make()
    with TemporaryDirectory() as t:
        checks=[verify(tag,stage(tag),Path(t)) for tag in (sys.argv[1:] or NAMES)]
        if not all(checks):sys.exit(2)
