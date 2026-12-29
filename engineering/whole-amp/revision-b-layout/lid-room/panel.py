"""Build a private Main plug trial. Keep the numbered contact positions and signaled pins intact."""
from pathlib import Path
from collections import Counter
from tempfile import TemporaryDirectory
import sys,re,uuid,shutil,json,hashlib,subprocess
import sexpdata as sx
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
P=L/'boards-review'
OUT=L/'access-review'
BASE=L/'board-set/evidence/project.json'
NATIVE=Path('main/Main_B.kicad_pcb')
SCH='main/18_headers.kicad_sch'
LIB='library/B1_main.kicad_sym'
FIRST='Molex_Micro-Fit_3.0_43045-0400_2x02_P3.00mm_Horizontal'
SECOND='Molex_Micro-Fit_3.0_43045-0412_2x02_P3.00mm_Vertical'
OLD='430450402'
NEW='430450414'
CONNECTORS=tuple(f'J101{k}'for k in '12345679')
HOLD=dict(release=False,hardware_verified=False,operation_authorized=False)
sha=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
read=lambda f:json.loads(f.read_bytes())
sym=sx.Symbol


def items(p,name):
    return [row for row in p if type(row)==list and str(row[0])==name]


def one(p,name):
    result,=items(p,name)
    return result


def unique(ref,node,number):
    tag=f'Main/Panel/{ref}/{number}/{sx.dumps(node)}'
    return [sym('uuid'),str(uuid.uuid5(uuid.NAMESPACE_URL,tag))]


def header(text,library):
    old=sx.loads(text)
    ref=next(p[2]for p in items(old,'property')if p[1]=='Reference')
    assert ref in CONNECTORS and old[1]=='Connector_Molex:'+FIRST
    assert len(one(old,'at'))==3
    fp=sx.loads(library.read_text())
    assert fp[1]==SECOND
    keep={row[1]:row for row in items(old,'pad')if row[1]}
    assert set(keep)==set('1234')
    output=[old[0],'Connector_Molex:'+SECOND,one(old,'layer'),one(old,'uuid'),one(old,'at')]
    output+=[one(fp,key)for key in ('descr','tags')]
    output+=items(old,'property')
    output+=[one(old,key)for key in ('path','sheetname','sheetfile')]
    for i,row in enumerate(fp[2:]):
        kind=str(row[0])
        if kind in ('version','generator','layer','descr','tags','property'):continue
        if kind=='pad'and row[1]:
            assert all(f in keep[row[1]]for f in row[2:]),(row,keep[row[1]])
            row=keep[row[1]]
        elif kind.startswith('fp_')or kind=='pad':
            assert not items(row,'uuid')
            token=unique(ref,row,i)
            if kind=='fp_text':row.insert(row.index(one(row,'effects')),token)
            else:row.append(token)
        output.append(row)
    assert len(items(output,'pad'))==6
    return '\n\t'+sx.dumps(output)


def replace(text,library):
    expr=r'\n\t\(footprint "Connector_Molex:'+re.escape(FIRST)+r'".*?\n\t\)'
    result,n=re.subn(expr,lambda x:header(x[0],library),text,flags=re.S)
    assert n==8 and FIRST not in result
    return result


def source():
    record=read(BASE)
    assert not record['release']and all(sha(P/k)==v for k,v in record['candidate'].items())
    data={k:v for k,v in record['candidate'].items()if k.startswith('main/')or k==LIB}
    for variant in set(re.findall(r'\(footprint "Renegade_B1:([^"]+)"',(P/NATIVE).read_text())):
        key=f'library/Renegade_B1.pretty/{variant}.kicad_mod'
        data[key]=record['candidate'][key]
    return data


def build(root,lib,board=None):
    assert root.parent==L and root.name.startswith('.panel-')and not root.exists()
    for rel,key in source().items():
        dst=root/rel
        dst.parent.mkdir(exist_ok=True,parents=True)
        if rel==str(NATIVE):
            revised=replace((P/rel).read_text(),lib/(SECOND+'.kicad_mod'))
            if board:revised=board(revised)
            dst.write_text(revised)
        elif rel in (SCH,LIB):
            text=(P/rel).read_text()
            assert (text.count(FIRST),text.count(OLD))==((9,8)if rel==SCH else (1,0))
            dst.write_text(text.replace(FIRST,SECOND).replace(OLD,NEW))
        else:
            shutil.copyfile(P/rel,dst)
            assert sha(dst)==key
    print('panel.py',len(source()),sha(root/NATIVE),flush=True)


if __name__=='__main__':
    assert __debug__
    build(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
