"""Make one disposable Main routing trial. Compare it with the saved Drive pair design."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sys
import subprocess
import json
import vent_cut as vents
import film_trial as film
from split_check import prepare,MAIN,sha,read,E,cli,dump

PAIR=E/'drive-pairs-check.json'
SOURCE=E/'drive-pairs.patch'
RULE=MAIN.with_suffix('.kicad_dru')


def inputs():
    return {p.name:sha(p)for p in (Path(__file__),Path(vents.__file__),MAIN,PAIR,SOURCE,RULE,
           MAIN.with_name(film.SHEET),MAIN.with_suffix('.kicad_pro'))}


def project(folder):
    assert folder.is_dir()
    with patch.object(film.check,'design',film):
        board=prepare(folder)
    data=read(PAIR)
    assert sha(SOURCE)==data['patch_sha256'] and sha(board)==data['prepared_pcb']
    assert sha(board.with_name(film.SHEET))==data['replayed_drive']
    assert sha(board.with_suffix('.kicad_dru'))==sha(RULE)==data['candidate']['rules']
    assert not data['release'] and data['moving_film']
    return board


def native(folder,filename):
    results={}
    for edge,ext,args in [('sch','.kicad_sch',('erc',)),('pcb','.kicad_pcb',
                   ('drc','--refill-zones','--save-board','--schematic-parity','--all-track-errors'))]:
        output=folder/(edge+'.json')
        cli(edge,*args,'--severity-all','--format','json','-o',output,filename.with_suffix(ext))
        r=read(output)
        assert set(r['included_severities'])=={'error','warning','exclusion'}
        if edge=='sch':
            rows=[v for page in r['sheets']for v in page['violations']]
            results.update(erc=len(rows),ignored=[v['key']for v in r['ignored_checks']])
        else:
            rows=r['violations']+r['schematic_parity']+r['unconnected_items']
            results.update({k:len(r[k])for k in ('violations','schematic_parity','unconnected_items','ignored_checks')})
        if rows:
            for q in rows[:12]:print(q['type'],q['description'],str(q.get('items'))[:290],flush=True)
        assert not rows,(edge,len(rows))
    return results


def build(root):
    stamp=inputs()
    with TemporaryDirectory(dir=root)as f:
        temp=Path(f)
        board=project(temp)
        older=temp/'old.pcb'
        older.write_bytes(board.read_bytes())
        board.write_text(vents.board(board.read_text()))
        delta=subprocess.run(['diff','-U3',older,board],capture_output=True)
        assert delta.returncode==1 and not delta.stderr
        change=('--- a/'+board.name+'\n+++ b/'+board.name+'\n').encode()+b''.join(delta.stdout.splitlines(True)[2:])
        p=temp/'vent-cut.patch'
        p.write_bytes(change)
        before=sha(board)
        board.write_bytes(older.read_bytes())
        subprocess.run(['patch','-p1','-F','0','-i',str(p)],cwd=temp,check=True)
        assert sha(board)==before
        tests=native(temp,board)
        answer=dict(base=sha(older),before=before,pcb=sha(board),drive=sha(board.with_name(film.SHEET)),
           checks=tests,inputs=stamp,changes=vents.SHIFT,centers=vents.CENTERS,diameter_mm=vents.DIAMETER,
           gnd_radius_mm=vents.FILL_RADIUS,patch_sha256=sha(p),kicad=cli('version').strip(),release=False,
           hardware_verified=False,method='Two centered gas paths in the upper Main board. Geometry trial only.')
        assert inputs()==stamp
        (root/'main-vent.patch').write_bytes(change)
        board.replace(root/'main-vent.kicad_pcb')
        dump(root/'main-vent.json',answer)
        print('vent_build.py',answer['pcb'],tests,flush=True)


if __name__=='__main__':build(Path(sys.argv[1]).resolve())
