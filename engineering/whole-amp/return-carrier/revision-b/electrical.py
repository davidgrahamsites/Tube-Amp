"""Verify both T05-B electrical exports. Check XML and symbol inventory against a pin-level contract."""
from pathlib import Path
from xml.etree import ElementTree as ET
import sys,json
from population import D,read,contract,check
sys.path.insert(0,str(D/'proof'))
import pin_audit as a
import protected


def run(home):
    expected=check(contract())
    assert expected==read(home/'intent.json')
    assert protected.identities()==read(D/'evidence/protected.json')
    records={}
    for key in ('electrical','.'):
        f=home/key
        erc=read(f/'erc.json')
        assert len(erc['sheets'])==5 and all(not m['violations']for m in erc['sheets'])
        net=f/'request.xml'
        xml=ET.parse(net)
        assert a.normalized(xml,expected)==expected
        records[key]=a.digest(net)
    assert sum(len(x['pins'])for x in expected.values())==145
    anchors=a.symbols(home)
    tests=a.challenges(xml,expected)
    report=dict(components=expected,checks=tests,no_connect=['U2.16'],xml_sources=records,
        symbol_anchors=anchors,schematic_hashes={p.name:a.digest(p) for p in home.glob('*.kicad_sch')},
        pin_count=145,revision='T05-B',hardware_verified=False,release=False)
    if '--check'in sys.argv:assert read(home/'identity.json')==json.loads(json.dumps(report))
    else:(home/'identity.json').write_text(json.dumps(report,indent=1,ensure_ascii=False)+'\n')
    print('electrical.py',len(expected),'parts, 145 pins, two XML checks and',len(tests),'challenge cases')


if __name__=='__main__':run(Path(sys.argv[1]).resolve())
