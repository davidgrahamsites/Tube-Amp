"""Link to installed and project libraries. Never write into either set."""
import json
from os.path import relpath
from sources import ROOT,AMP,APP,LIB,REV,sha

HOMES={'Renegade_B':REV/'cad/library/Renegade_B.pretty',
       'Renegade_Selected':ROOT/'engineering/component-selection/footprints/Renegade_Selected.pretty',
       'Renegade_Whole':AMP/'libraries/Renegade_Whole.pretty',
       'Renegade_Trial':LIB/'packages/Renegade_Trial.pretty'}


def attach(directory):
    primary,=[x for x in directory.glob('*.kicad_sch') if '(sheet_instances' in x.read_text()]
    path=primary.with_suffix('.kicad_pro')
    if not path.exists():path.write_text(json.dumps(dict(meta=dict(filename=path.name,version=1)),indent=2)+'\n')
    if any('Renegade_B:' in p.read_text() for p in directory.glob('*.kicad_sch')):
        path=relpath((REV/'cad/library/Renegade_B.kicad_sym').resolve(),directory.resolve())
        table=f'(sym_lib_table (version 7) (lib (name "Renegade_B") (type "KiCad") (uri "${{KIPRJMOD}}/{path}") (options "") (descr "Renegade B component pin maps")))'
        (directory/'sym-lib-table').write_text(table+'\n')
    entries=['(fp_lib_table (version 7)']
    for name,src in HOMES.items():
        if name=='Renegade_B' and not any('"Renegade_B:' in a.read_text() for a in directory.glob('*.kicad_sch')):continue
        assert src.is_dir()
        relative=relpath(src.resolve(),directory.resolve())
        entries.append(f'  (lib (name "{name}") (type "KiCad") (uri "${{KIPRJMOD}}/{relative}") (options "") (descr "Existing Renegade component library"))')
    (directory/'fp-lib-table').write_text('\n'.join(entries+[')','']))


def footprints(parts):
    hits={}
    for part in parts.values():
        name=part.get('footprint')
        if not name or name in hits:continue
        lib,entry=name.split(':',1)
        src=HOMES.get(lib,APP/f'SharedSupport/footprints/{lib}.pretty')
        package=src/(entry+'.kicad_mod')
        assert package.is_file(),name
        hits[name]=sha(package)
    return hits


def archive_jr4(footprint):
    from drafting import child,children
    from kicad_factory import parse
    key='Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal'
    assert footprint==key
    def pads(fp):
        z=[]
        rotation=float((child(fp,'at') or [None,0,0,0])[3])
        for p in children(fp,'pad'):
            def field(k):
                return (child(p,k) or [''])[1:]
            pos=list(map(float,field('at')))
            angle=(pos[2] if len(pos)>2 else 0.)-rotation
            z.append(dict(pin=p[1],type=p[2],shape=p[3],position=pos[:2],angle=angle%360,
                 size=field('size'),drill=field('drill'),layers=field('layers'),
                 roundrect_ratio=field('roundrect_rratio'),chamfer=field('chamfer')))
        return sorted(z,key=lambda t:t['pin'])
    board=LIB/'boards/Renegade_Reverb.kicad_pcb'
    library=APP/('SharedSupport/footprints/Connector_Molex.pretty/'+key+'.kicad_mod')
    saved,=[fp for fp in children(parse(board.read_text()),'footprint') if fp[1]==key]
    assert child(saved,'property')[2]=='JR4' and child(saved,'layer')[1]=='F.Cu'
    a=pads(saved)
    b=pads(parse(library.read_text()))
    assert a==b and len(a)==5,(a,b)
    return dict(ref='JR4',board=key,qualified='Connector_Molex:'+key,pads=a,sha256=sha(library))
