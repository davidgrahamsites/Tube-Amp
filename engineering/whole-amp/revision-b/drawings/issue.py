"""Issue or verify a separate design study. Leave every source design and board intact."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
import shutil
import archive
import accept
import library_links
from sources import REV,ROOT,sha,CLI,execute,export
from pin_map import check


def choices(folder,tag):
    if tag=='reverb-reference':
        base=check(folder,'Reverb')
        parts=archive.devices(base)
        info=library_links.archive_jr4(next(r['footprint'] for r in base['members'] if r['ref']=='JR4'))
        return archive.reference,parts,dict(jr4=info)
    if tag=='reverb':
        import reverb_b
        contract=reverb_b.circuit(folder)
        return reverb_b.draw,contract.parts,contract.diff()
    if tag=='main':
        import main_b
        contract=main_b.circuit(folder)
        return main_b.draw,contract.parts,contract.diff()
    if tag=='power':
        import pc_b
        contract=pc_b.circuit(folder)
        return pc_b.draw,contract.parts,contract.diff()
    raise ValueError(tag)


def files(target):
    return {p.name:sha(p) for p in sorted(target.iterdir()) if p.suffix in ('.kicad_sch','.kicad_pro') or p.name in ('fp-lib-table','sym-lib-table')}


def verify(folder,tmp,tag,write=False):
    directory=REV/'cad'/tag
    assert directory.parent==REV/'cad' and not directory.is_symlink()
    directory.mkdir(exist_ok=True,parents=True)
    author,parts,evidence=choices(folder,tag)
    assert not list(directory.glob('*.kicad_pcb'))
    name=tag+'-schematic.json'
    record=REV/'evidence'/name
    known=json.loads(record.read_text()) if record.is_file() else {}
    before=files(directory)
    if write and before!=known.get('files',{}):
        raise ValueError('Stop. Drawing changed outside the generator. Compare it before issuing a replacement.')
    if not write:assert before and before==known['files']
    with TemporaryDirectory(dir=tmp) as scratch:
        root=Path(scratch)
        proposal,pages=author(folder,root/'stage')
        preview=export(proposal,root,proposal.stem)
        assert preview['erc']==0,preview
        proof=accept.compare(parts,root,proposal.stem)
        assert len(pages)+1==preview['sheets']
        match=library_links.footprints(parts)
        if write:
            assert set(before)<=set(files(proposal.parent))
            for f in files(proposal.parent):
                if not f.endswith('-lib-table'):shutil.copyfile(proposal.parent/f,directory/f)
            library_links.attach(directory)
        for f,h in files(proposal.parent).items():
            if not f.endswith('-lib-table'):assert sha(directory/f)==h,f
        published=directory/proposal.name
        parts_check=export(published,tmp,proposal.stem,True)
        final=accept.compare(parts,tmp,proposal.stem)
        assert proof==final and parts_check['erc']==0
        result=dict(hardware_verified=False,pcb_authorized=False,kicad=execute([CLI,'version']),
           files=files(directory),details=evidence,pages=pages,checks=final,
           packages=match,observed=parts_check)
        if write:record.write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n')
        else:assert known==result
        print(final['report'],flush=True)


if __name__=='__main__':
    folder=Path(sys.argv[1]).resolve()
    tmp=Path(sys.argv[2]).resolve()
    assert ROOT not in tmp.parents and ROOT!=tmp
    tmp.mkdir(exist_ok=True,parents=True)
    verify(folder,tmp,sys.argv[3],'--issue' in sys.argv[4:])
