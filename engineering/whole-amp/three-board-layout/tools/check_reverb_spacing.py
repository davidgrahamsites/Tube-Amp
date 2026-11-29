"""Prove both functional clearance rules catch new copper. Only edits temporary board copies."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

import pcbnew as k
from check_layout import BOARDS, CLI, MODULE, digest


def control():
    source=BOARDS/'Renegade_Reverb.kicad_pcb'
    before=digest(source)
    with tempfile.TemporaryDirectory(prefix='renegade-spacing-') as d:
        folder=Path(d)
        target=folder/source.name
        b=k.LoadBoard(str(source))
        for ext in ('.kicad_pro','.kicad_dru'):
            shutil.copyfile(source.with_suffix(ext),target.with_suffix(ext))
        (folder/'fp-lib-table').write_text((BOARDS/'fp-lib-table').read_text().replace('${KIPRJMOD}',str(BOARDS)))
        def trace(name,y):
            t=k.PCB_TRACK(b)
            t.SetLayer(k.F_Cu)
            t.SetNet(b.FindNet(name))
            t.SetWidth(300000)
            t.SetStart(k.VECTOR2I(79000000,round(y*1e6)))
            t.SetEnd(k.VECTOR2I(82000000,round(y*1e6)))
            b.Add(t)
            return t.m_Uuid.AsString()
        targets={}
        for name,net,y,delta in [('CB124 Tube dry','MIX_OUT',44,1.30),('CB124 Protected wet','WET_AC',48,.70)]:
            targets[name]={trace(net,y),trace('GND',y+delta)}
        k.SaveBoard(str(target),b)
        report=folder/'drc.json'
        subprocess.run([CLI,'pcb','drc','--format','json','--severity-all','--all-track-errors','-o',str(report),str(target)],check=True,stdout=subprocess.DEVNULL)
        violations=json.loads(report.read_text())['violations']
        result={}
        for name,items in targets.items():
            hits=[v['description'] for v in violations if v['type']=='clearance' and items=={i['uuid'] for i in v['items']}]
            assert hits and all(name in description for description in hits), (name,hits)
            result[name]=hits[0]
    assert before==digest(source)
    return {'board_sha256':before,'deliberate_close_tracks_detected':result}


if __name__=='__main__':
    (MODULE/'review/reverb-spacing-controls.json').write_text(json.dumps(control(),indent=2)+'\n')
