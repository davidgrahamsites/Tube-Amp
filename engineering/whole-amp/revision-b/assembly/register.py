"""Write the blank inspection register and an integrity receipt. Never read or overwrite a filled record."""
from collections import Counter
from hashlib import sha256
import csv
import io
import json
from pathlib import Path
import sys
import cards
import checklist
from records import E,Inputs

DEPTH=('as_built','method_limit','instrument','actual_result','uncertainty','record','operator','date','reviewer','outcome')
OUT='inspection-blank.csv'
META='inspection.json'


def packet():
    src=Inputs()
    p=cards.plan(src)+list(checklist.cards())
    register={}
    for r in p:
        source=r['source']
        file=E/source.split('#')[0]
        assert file.is_file(),source
        if '#' in source:
            assert 'id="'+source.split('#')[1]+'"' in file.read_text()
        assert all(r.values())
        rid='I-'+sha256(json.dumps(r,sort_keys=True).encode()).hexdigest()[:10].upper()
        assert rid not in register
        register[rid]=dict(id=rid,**r,**dict.fromkeys(DEPTH,''))
    summary=dict(scope='Revision B development drawing. Blank checks only. Reconcile with the actual release before use.',
        hardware_verified=False,power_authorized=False,assembly_released=False,completed=0,rows=len(register),
        totals=Counter(row['group'] for row in register.values()),inputs=src.hashes,
        scripts={p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(Path(__file__).parent.glob('*.py'))})
    assert summary['totals']['Trace']==783 and summary['totals']['Wire']==180 and len(register)==2181
    assert summary['totals']['Socket pin']==16 and summary['totals']['Shunt']==2
    return register,summary


def emit(register):
    stream=io.StringIO(newline='')
    w=csv.DictWriter(stream,fieldnames=list(next(iter(register.values()))),lineterminator='\n')
    w.writeheader()
    w.writerows(register.values())
    return stream.getvalue().encode('utf-8-sig')


def check_blank(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames or not set(DEPTH)<=set(reader.fieldnames):
            raise ValueError('Unexpected inspection file. Preserve the original.')
        for r in reader:
            if any(r[k]!='' for k in DEPTH) or None in r:
                raise ValueError('The template contains data. Preserve the filled file.')


def write(save=False):
    register,meta=packet()
    data=emit(register)
    meta['register_sha256']=sha256(data).hexdigest()
    if (E/OUT).exists():
        check_blank(E/OUT)
    for name,content in [(OUT,data),(META,(json.dumps(meta,indent=2)+'\n').encode())]:
        if save:
            (E/name).write_bytes(content)
        if (E/name).read_bytes()!=content:
            raise ValueError('Stale desk register. Check '+name)
    print(OUT,len(register),meta['totals'])


if __name__=='__main__':
    if sys.argv[1:] not in (['--write'],['--check']):
        raise SystemExit('Use --write or --check')
    write(sys.argv[1]=='--write')
