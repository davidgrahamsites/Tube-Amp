"""Separate the front plug mouth and C601. Keep the JR1 pin order and electrical ratings."""
from pathlib import Path
import sys,re,json,uuid,shutil,hashlib
HERE=Path(__file__).resolve().parent
L=HERE.parent
E=HERE/'evidence'
S=L/'boards-review'
ROOT=L/'plug-review'
NAME=Path('reverb/Reverb_B.kicad_pcb')
PROOF=L/'board-set/evidence/project.json'
PRE=S/NAME
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
read=lambda p:json.loads(p.read_bytes())
HOLD=dict(release=False,hardware_verified=False,operation_authorized=False)
MOVES={'JR1':('21.805 64.5 180','21.805 66 180'),'C601':('11.4 57.3 90','11.4 56 90')}
PATHS=[
 ('GND','In1.Cu',.6,[(14.2,64.5),(13.3,64.5),(7.6,58.8),(7.6,44.2),(11.9,39.9)],
        [(14.2,66),(13.3,66),(7.4,60.1),(7.4,44.4),(11.9,39.9)]),
 ('IN_AC','F.Cu',.3,[(16.9,53.7),(16.9,52.8),(11.4,47.3)],[(16.9,53.7),(16.9,51.5),(11.4,46)]),
 ('PA_RETURN_TO_MIX','In2.Cu',.3,[(21.8,64.5),(21.8,57.3)],[(21.8,66),(21.8,57.3)]),
 ('PA_RETURN_TO_MIX','In2.Cu',.3,[(24.1,57.3),(11.4,57.3)],[(24.1,57.3),(12.7,57.3),(11.4,56)])]


def one(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)


def reroute(text):
    for part,(a,b) in MOVES.items():
        pos=text.index('(at '+a+')')
        start=text.rindex('\n\t(footprint',0,pos)
        end=text.index('\n\t)',pos)
        assert f'(property "Reference" "{part}"'in text[start:end]
        text=one(text,'(at '+a+')','(at '+b+')')
    lines=re.findall(r'\n\t\(segment\b.+?\n\t\)',text,re.S)
    add=[]
    for net,layer,width,old,new in PATHS:
        def elem(a,b):
            return [f'(start {a[0]:g} {a[1]:g})',f'(end {b[0]:g} {b[1]:g})',f'(width {width:g})',
                    f'(layer "{layer}")',f'(net "{net}")']
        for a,b in zip(old,old[1:]):
            pattern=elem(a,b)
            oldrow,=[q for q in lines if all(item in q for item in pattern)]
            text=one(text,oldrow,'')
        for a,b in zip(new,new[1:]):
            x,y=[abs(v-u)for v,u in zip(a,b)]
            assert max(x,y)>0 and (min(x,y)==0 or abs(x-y)<.00001)
            row=' '.join(elem(a,b))
            key=uuid.uuid5(uuid.NAMESPACE_URL,'Reverb-connector/'+row)
            add.append(f'\n\t(segment {row} (uuid "{key}"))')
    k=text.index('\n\t(segment')
    return text[:k]+''.join(add)+text[k:]


def inputs():
    d=read(PROOF)
    assert not d['release']and d['board_hash']==d['boards']['power']['board_hash']
    assert all(sha(S/k)==v for k,v in d['candidate'].items())
    files={k:v for k,v in d['candidate'].items()if k.startswith('reverb/')or k=='library/B1_reverb.kicad_sym'}
    for name in set(re.findall(r'\(footprint "Renegade_B1:([^"]+)"',PRE.read_text())):
        f='library/Renegade_B1.pretty/'+name+'.kicad_mod'
        files[f]=d['candidate'][f]
    assert len(files)==20,len(files)
    return files


def build(dst):
    assert dst.parent==L and dst.name.startswith('.entry-')and not dst.exists()
    files=inputs()
    for name,signature in files.items():
        f=dst/name
        f.parent.mkdir(exist_ok=True,parents=True)
        if name==str(NAME):f.write_text(reroute(PRE.read_text()))
        else:
            shutil.copyfile(S/name,f)
            assert sha(f)==signature
    print('entry.py',len(files),sha(dst/NAME),flush=True)


if __name__=='__main__':
    assert __debug__
    build(Path(sys.argv[1]).resolve())
