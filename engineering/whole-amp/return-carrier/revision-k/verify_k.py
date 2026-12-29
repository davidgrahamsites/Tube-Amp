"""Build, check or replay the K value change in a disposable KiCad project."""
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys,json
from plan_k import H,HERE,E,PCB,SCH,BLOCK,PARTS,TAG,identity,parent,native_bytes,routes,shapes,read,save,sha
import project_h,windows_h,seal_h

BOARD=HERE/'board'
PACKET=(*seal_h.PACKET,'delta.json')
HE=H/'evidence'

def check_board(folder):
    locked=parent()
    signed=seal_h.files(folder)
    assert signed.keys()==locked['files'].keys()
    for name in signed:assert (folder/name).read_bytes()==native_bytes(name),name
    return signed

def manifest(folder,evidence):
    signed=check_board(folder)
    inputs=[HERE/n for n in ('plan_k.py','inspect_k.py','verify_k.py')]
    inputs.extend([HE/'seal.json',*(E/(page+'.json') for _,page,_ in PARTS.values())])
    assert read(evidence/'identity.json')==identity()
    assert read(evidence/'geometry.json')['board_sha256']==signed[PCB]
    return dict(**BLOCK,revision=TAG,files=signed,evidence={k:sha(evidence/k)for k in PACKET},
                inputs={str(p.relative_to(HERE.parent)):sha(p) for p in inputs})

def compare(folder):
    def viewer(d):return json.loads((d/'copper.js').read_text().split('=',1)[1].rstrip(';\n'))
    a=viewer(HE)
    b=viewer(folder)
    for field in ('vias','planes','tracks','layerNames'):assert a[field]==b[field],field
    assert set(a['parts'])==set(b['parts'])
    delta={}
    for key,x in a['parts'].items():
        y=b['parts'][key]
        change={n:[x[n],y[n]]for n in x if x[n]!=y[n]}
        if change:
            assert set(change)=={'name','code','part'}
            delta[key]=change
    assert set(delta)==set(PARTS)
    return dict(**BLOCK,parent='T05-H',revision=TAG,values=delta,unchanged_pins=799,
        unchanged_tracks=len(a['tracks']),unchanged_vias=len(a['vias']),unchanged_planes=len(a['planes']),
        unchanged_positions=len(a['parts']),c148_unchanged=True,
        note='The changed and removed tracks in geometry.json refer to the original G control. K retains all H copper.')

def verify(w,cli,kpy):
    def job(*args):run(args,cwd=w,check=True)
    job(cli,'sch','export','netlist','--format','kicadxml','-o','request.xml',SCH)
    job(cli,'sch','erc','--severity-all','--format','json','-o','erc.json',SCH)
    with patch.object(project_h,'identity',identity):proof=project_h.verify(w)
    proof.update(source=sha(w/'01_filter.kicad_sch'),board_parent=sha(H/'board'/PCB),old_pin_changes=[],
                 control='T05-H',value_changes=sorted(PARTS))
    save(w/'electrical.json',proof)
    job(cli,'pcb','drc','--refill-zones','--all-track-errors','--schematic-parity',
        '--severity-all','--format','json','-o','drc.json',PCB)
    job(kpy,'-B',HERE/'inspect_k.py',w)
    job(cli,'pcb','export','svg','--mode-multi','--black-and-white','--exclude-drawing-sheet',
        '--drill-shape-opt','0','--layers','F.Cu,F.Mask,F.Paste,B.Cu,B.Mask,B.Paste','-o','plots/',PCB)
    with patch.object(windows_h,'shapes',shapes):windows_h.measure(w,False)
    save(w/'delta.json',compare(w))
    print('verify_k.py',read(w/'delta.json'))

def execute(mode,cli,kpy):
    assert mode in ('--install','--replay','--test')
    publish=mode=='--install'
    replay=mode=='--replay'
    with TemporaryDirectory(prefix='renegade-k-') as tmp:
        work=Path(tmp)/'carrier-k'
        if replay:
            stored=manifest(BOARD,E)
            assert stored==read(E/'seal.json')
            seal_h.place(BOARD,work,stored['files'])
        else:
            for name in parent()['files']:
                dest=work/name
                dest.parent.mkdir(exist_ok=True,parents=True)
                dest.write_bytes(native_bytes(name))
        (work/'plots').mkdir()
        save(work/'identity.json',identity())
        for name in ('additions.json','placement.json','legends.json'):
            (work/name).write_text((HE/name).read_text().replace('T05-H',TAG))
        design=routes()
        save(work/'fine.json',design)
        save(work/'both.json',dict(positions=design['positions']))
        verify(work,cli,kpy)
        data=manifest(work,work)
        if publish:
            assert not BOARD.exists() and not (E/'seal.json').exists()
            seal_h.place(work,BOARD,data['files'])
            seal_h.place(work,E,PACKET)
            assert data==manifest(BOARD,E)
            save(E/'seal.json',data)
        if replay:
            # KiCad dates the two rule reports. Check their contents independently.
            for n in PACKET:
                if n not in ('erc.json','drc.json'):assert data['evidence'][n]==stored['evidence'][n],n
            assert data['files']==stored['files']

if __name__=='__main__':
    assert __debug__
    if sys.argv[1:]==['--check']:assert manifest(BOARD,E)==read(E/'seal.json')
    else:execute(*sys.argv[1:])
    print('verify_k.py',sys.argv[1],TAG,'30 native files. Hold.')
