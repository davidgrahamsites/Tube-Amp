"""Keep the rejected routing delta and verify the three short markers in an isolated project."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys
from vent_build import project,native,E,sha,dump,read,cli
import vent_wide

ROOT=Path(__file__).resolve().parent
PATCH=E/'main-wide-rejected.patch'
RECORD=E/'main-wide-rejected.json'


def run(folder,check):
    with TemporaryDirectory(dir=folder)as tmp:
        temp=Path(tmp)
        board=project(temp)
        initial=sha(board)
        text=vent_wide.board(board.read_text())
        board.write_text(text)
        assert sha(board)==read(E/'main-wide-check.json')['before']
        subprocess.run(['patch','-p1','-F','0','-i',str(PATCH)],cwd=temp,check=True)
        rejected=sha(board)
        try:native(temp,board)
        except AssertionError as err:
            assert err.args==(('pcb',3),),err.args
        else:raise AssertionError('Expected the failed-board check to stop the trial.')
        sch=read(temp/'sch.json')
        pcb=read(temp/'pcb.json')
        assert not any(r['violations']for r in sch['sheets'])
        assert not any(pcb[k]for k in ('unconnected_items','ignored_checks','schematic_parity'))
        rows=pcb['violations']
        assert len(rows)==3 and all(row['type']=='shorting_items'for row in rows)
        for row in rows:
            assert all(t in row['description']for t in ('DR_TREBLE_TOP','COIL_CH'))
        rows.sort(key=lambda r:str(r['items'][0]['pos']))
        record=dict(original=initial,reverted_from=read(E/'main-wide-check.json')['before'],
          rejected_input=rejected,pcb=sha(board),kicad=cli('version').strip(),markers=rows,
          inputs={x.name:sha(x)for x in (Path(__file__),Path(vent_wide.__file__),PATCH,E/'main-wide-check.json')},
          release=False,hardware_verified=False,rejected=True)
        if check:assert read(RECORD)==record
        else:dump(RECORD,record)
        print('wide_rejected.py',len(rows),rejected)


if __name__=='__main__':run(Path(sys.argv[1]).resolve(),'--check'in sys.argv)
