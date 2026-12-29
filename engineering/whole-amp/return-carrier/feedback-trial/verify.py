"""Verify a one-sheet overlay in a private twenty-sheet project. Never write to G."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
from subprocess import run
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from overlay import PAGE, NETWORK, build

HERE=Path(__file__).resolve().parent
G=HERE.parent/'revision-g'
E=HERE/'evidence'
SOURCE=G/'board'
CLI=Path('/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')
COMPARE=Path.home()/'.codex/skills/circuit-design-skill-ladder/references/schematic-humanizer/scripts/compare_connectivity.py'
SCHEMATIC='T05_Return.kicad_sch'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def sealed():
    seal=read(G/'evidence/seal.json')
    assert seal['revision']=='T05-G' and seal['hold'] and not seal['release']
    for name,sha in seal['files'].items():
        assert digest(SOURCE/name)==sha,name
    assert digest(G/'evidence/identity.json')==seal['evidence']['identity.json']
    return seal


def native(work,mode):
    """Run all ERC severities and read the complete native graph."""
    xml=work/(mode+'.xml')
    erc=work/(mode+'.json')
    def cli(*args):
        run([CLI,'sch',*args,SCHEMATIC],cwd=work,check=True)
    cli('export','netlist','--format','kicadxml','-o',xml)
    cli('erc','--severity-all','--format','json','-o',erc)
    report=read(erc)
    assert set(report['included_severities'])=={'error','warning','exclusion'}
    assert len(report['sheets'])==20 and not report['ignored_checks']
    issues=[v for sheet in report['sheets'] for v in sheet['violations']]
    if mode=='baseline':
        assert not issues,issues[:5]
    else:
        # Keep the three open footprint assignments visible. Do not waive an ERC finding.
        assert len(issues)==3 and all(i['severity']=='warning' and i['type']=='footprint_filter'
            and 'footprint ()' in i['description'] and len(i['items'])==1 for i in issues),issues[:5]
        assert {i['items'][0]['description'].split()[1] for i in issues}==set(NETWORK)
        (work/'open.json').write_text(json.dumps(sorted(issues,key=lambda v:v['items'][0]['description'])))
    doc=ET.parse(xml)
    refs={}
    for item in doc.findall('components/comp'):
        ref=item.get('ref')
        assert ref not in refs
        lib=item.find('libsource')
        refs[ref]=dict(value=item.findtext('value'),footprint=item.findtext('footprint') or '',
                       device=lib.get('lib')+':'+lib.get('part'))
    terms={}
    for net in doc.findall('nets/net'):
        for node in net.findall('node'):
            key=node.get('ref')+'.'+node.get('pin')
            assert key not in terms
            terms[key]=net.get('name')
    return refs,terms


def validate_baseline(refs,terms):
    origin=read(G/'evidence/identity.json')['components']
    assert len(origin)==len(refs)==288 and set(origin)==set(refs)
    for ref,props in refs.items():
        assert all(origin[ref][k]==v for k,v in props.items())
    flat={ref+'.'+p:net for ref,r in origin.items() for p,net in r['pins'].items()}
    assert len(terms)==793 and flat=={p:'' if name.startswith('unconnected-') else
                                        name.rsplit('/',1)[-1] for p,name in terms.items()}


def expected(refs,terms):
    r=dict(refs)
    p=dict(terms)
    assert p['U1.6']==p['U1.7']==p['R119.1']=='EQMID'
    prefix=p['U1.5'].removesuffix('BIAS5')
    assert prefix.startswith('/') and prefix.endswith('/')
    def local(name):
        return prefix+name if name in ('FB','COMP') else name
    p['U1.6']=local('FB')
    for name,(value,a,b) in NETWORK.items():
        assert name not in r
        r[name]=dict(value=value,footprint='',device='Device:'+name[0])
        p[name+'.1'],p[name+'.2']=local(a),local(b)
    return r,p


def canonical(refs,terms):
    nets={}
    for key,name in sorted(terms.items()):
        ref,pin=key.split('.')
        nets.setdefault(name,[]).append(dict(ref=ref,pin=pin))
    return dict(schema='schematic-connectivity-v1',
                components=[dict(ref=k,**v) for k,v in sorted(refs.items())],
                nets=[dict(name=k,pins=v) for k,v in sorted(nets.items())])


def summary(refs,pins,issues=()):
    canonical_json=json.dumps(canonical(refs,pins),sort_keys=True).encode()
    return dict(components=len(refs),pins=len(pins),nets_with_open_pins=len(set(pins.values())),
                open_pins=sum(n.startswith('unconnected-') for n in pins.values()),
                sheets=20,erc_violations=len(issues),erc_errors=0,erc_warnings=list(issues),graph_sha256=sha256(canonical_json).hexdigest())


def verify(save):
    print('feedback-trial verify.py · sealed G and U1B overlay',flush=True)
    seal=sealed()
    with TemporaryDirectory(prefix='T05-U1B-') as folder:
        w=Path(folder)
        assert HERE.parents[3] not in w.parents
        for name in seal['files']:
            if name.endswith('.kicad_pcb'):
                continue
            (w/name).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(SOURCE/name,w/name)
        before=native(w,'baseline')
        validate_baseline(*before)
        wanted=expected(*before)
        overlay=build((w/PAGE).read_text())
        (w/PAGE).write_text(overlay)
        after=native(w,'trial')
        for pairs in zip(wanted,after):
            left,right=pairs
            assert left==right,[(k,left.get(k),right.get(k)) for k in left.keys()|right.keys() if left.get(k)!=right.get(k)][:10]
        target=w/'intended.json'
        target.write_text(json.dumps(canonical(*wanted)))
        run([sys.executable,'-B',COMPARE,target,w/'trial.xml'],cwd=w,check=True)
        for name,sha in seal['files'].items():
            if name!=PAGE and not name.endswith('.kicad_pcb'):
                assert digest(w/name)==sha,name
        (w/'svg').mkdir()
        run([CLI,'sch','export','svg','-b','-n','-o',w/'svg',SCHEMATIC],cwd=w,check=True)
        sheets=list((w/'svg').glob('*.svg'))
        assert len(sheets)==20,[p.name for p in sheets]
        candidates=[s for s in sheets if all(ref in s.read_text() for ref in NETWORK)]
        assert len(candidates)==1,[p.name for p in sheets]
        # The export timestamp is volatile. Preserve all plot geometry and title-block text.
        image=re.sub(r'<title>.*?</title>', '<title>U1B feedback trial</title>', candidates[0].read_text())
        assert 'U1B trial only' in image
        report=dict(hold=True,release=False,operation_authorized=False,hardware_verified=False,
                    origin='T05-G',kicad=run([CLI,'version'],check=True,capture_output=True,text=True).stdout.strip(),
                    seal_sha256=digest(G/'evidence/seal.json'),protected_board_sha256=seal['files']['T05_Return.kicad_pcb'],
                    original_sheet_sha256=seal['files'][PAGE],overlay_sha256=digest(w/PAGE),
                    files={p.name:digest(p) for p in [HERE/'overlay.py',HERE/'verify.py',COMPARE]},
                    baseline=summary(*before),trial=summary(*after,read(w/"open.json")),added=NETWORK,
                    changed={k:[before[1].get(k),v] for k,v in after[1].items() if before[1].get(k)!=v})
        assert sealed()==seal
        assert len(report['changed'])==7
        print(report['baseline'],report['trial'],report['changed'])
        artifact={HERE/PAGE:overlay,E/'verification.json':json.dumps(report,indent=2)+'\n',E/'sheet.svg':image}
        for out,text in artifact.items():
            if save:
                out.write_text(text)
            else:
                assert out.read_text()==text,out.name


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--save',action='store_true')
    group.add_argument('--check',action='store_true')
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    verify(parser.parse_args().save)

