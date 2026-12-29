"""Prove the R605 correction by recreating the earlier position flag in a temporary directory."""
from plot import work,REVIEW
from pathlib import Path
import re,csv,shutil,hashlib
def compare(path,current,tmp):
    assert path.stem=='Reverb_B'
    old=tmp/'previous'
    old.mkdir()
    body=path.read_text()
    pos=body.index('(property "Reference" "R605"')
    mark='(attr through_hole exclude_from_pos_files)'
    where=body.index(mark,pos)
    assert where<body.index('\n\t)',pos)
    earlier=old/path.name
    earlier.write_text(body[:where]+body[where:].replace(mark,'(attr through_hole)',1))
    for suffix in ('.kicad_dru','.kicad_pro'):
        shutil.copyfile(path.with_suffix(suffix),earlier.with_suffix(suffix))
    out=old/path.stem
    work(earlier,out)
    def placements(d):
        with (d/'points.csv').open() as f:return list(csv.DictReader(f))
    a,b=placements(out),placements(current)
    outside,=[r for r in a if r['Ref']=='R605']
    assert [r for r in a if r!=outside]==b and len(b)==88
    def geometry(d):
        records={}
        for f in sorted(d.iterdir()):
            if f.suffix not in ('.gbr','.drl','.net'):continue
            raw='\n'.join(row for row in f.read_text().splitlines()if 'CreationDate,'not in row and not row.startswith(('G04 Created by KiCad','; DRILL file KiCad')))
            records[f.name]=hashlib.sha256(raw.encode()).hexdigest()
        return records
    before,now=geometry(out),geometry(current)
    assert now==before,(set(before.items())-set(now.items()))
    assert len(now)==14
    lines=[x for x in (current/'test.net').read_text().splitlines()if ' R605 ' in x]
    assert len(lines)==2 and {r[3:17].strip() for r in lines}=={'DRIVER','DRIVE_CAP'}
    return dict(prior_file=hashlib.sha256(earlier.read_bytes()).hexdigest(),previous=len(a),corrected=len(b),removed=outside,
      prior_equal=now,contact_records=lines,scope='One external 220 ohm load. Remove the on-board placement only. Copper, finishes, drill outputs, paste, outlines, IPC-D-356 and all retained placements agree across the flag change.')
