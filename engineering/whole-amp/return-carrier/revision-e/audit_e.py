"""Audit R17 explicitly. Contract it only after passing the complete two-node and part checks."""
from pathlib import Path
from xml.etree import ElementTree as ET
from copy import deepcopy
import sys,json
import lands_e as e
from lands_e import D,PARENT,read,BIAS
import electrical
from electrical import a,protected


def net(xml,key):
    row,=[q for q in xml.findall('nets/net') if q.get('name').split('/')[-1]==key]
    return row


def check_endpoints(xml,target):
    assert len(xml.findall('nets/net'))==32
    assert len(xml.findall('components/comp'))==62
    for key in ('MID_RAW',BIAS):
        node=net(xml,key)
        assert node.get('name')=='/02    Input filter and midpoint/'+key
        expected={(r,p)for r,v in target.items() for p,n in v['pins'].items() if n==key}
        assert len(node)==len(expected)
        assert {(v.get('ref'),v.get('pin'))for v in node}==expected
    part,=[v for v in xml.findall('components/comp')if v.get('ref')=='R17']
    assert part.findtext('value')=='10k' and part.findtext('footprint')==target['R17']['footprint']
    for key,value in target['R17']['fields'].items():
        assert part.findtext(f"fields/field[@name='{key}']")==value
    lib=part.find('libsource')
    assert lib.get('lib')+':'+lib.get('part')=='Device:R'
    assert not {'dnp','exclude_from_board','exclude_from_bom'} & {v.get('name')for v in part.findall('property')}
    assert sorted(p.get('pin')for p in xml.findall("nets/net/node[@ref='R17']"))==['1','2']


def parent_projection(doc,expected):
    xml=deepcopy(doc)
    check_endpoints(xml,expected)
    comp=xml.find('components')
    comp.remove(comp.find("comp[@ref='R17']"))
    divider=net(xml,'MID_RAW')
    divider.remove(divider.find("node[@ref='R17']"))
    input_pin=net(xml,BIAS)
    divider.append(input_pin.find("node[@ref='U1']"))
    xml.find('nets').remove(input_pin)
    return xml


def challenge(doc,expected):
    modes=['open_input','short_input','swapped','wrong_value','extra_endpoint']
    for mode in modes:
        xml=deepcopy(doc)
        divider,branch=net(xml,'MID_RAW'),net(xml,BIAS)
        pin=branch.find("node[@ref='U1']")
        if mode=='wrong_value':xml.find("components/comp[@ref='R17']/value").text='100'
        elif mode=='extra_endpoint':divider.append(deepcopy(pin))
        elif mode=='swapped':
            branch.find("node[@ref='R17']").set('pin','1')
            divider.find("node[@ref='R17']").set('pin','2')
        else:
            branch.remove(pin)
            if mode=='short_input':divider.append(pin)
        try:check_endpoints(xml,expected)
        except AssertionError:continue
        raise AssertionError(mode)
    return modes


def run(home,check):
    assert D.parents[2] not in home.parents and home.name=='carrier-e'
    expected=e.base.native_map(e.target())
    old=read(PARENT/'evidence/intent.json')
    assert expected==read(home/'intent.json')
    assert protected.identities()==read(D/'evidence/protected.json')
    records={}
    for key in ('electrical','.'):
        folder=home/key
        erc=read(folder/'erc.json')
        assert len(erc['sheets'])==5 and all(not s['violations']for s in erc['sheets'])
        xml=ET.parse(folder/'request.xml')
        projected=parent_projection(xml,expected)
        assert a.normalized(projected,old)==old
        records[key]=a.digest(folder/'request.xml')
    tests=a.challenges(projected,old)+challenge(xml,expected)
    anchors=a.symbols(home)
    assert len(tests)==14
    files={p.name:a.digest(p)for p in home.glob('*.kicad_sch')}
    assert len(files)==5 and all('(rev "T05-E")'in (home/p).read_text()for p in files)
    report=dict(components=expected,checks=tests,no_connect=['U2.16'],xml_sources=records,symbol_anchors=anchors,
                schematic_hashes=files,pin_count=147,nets_including_nc=32,revision='T05-E',
                hardware_verified=False,operation_authorized=False,release=False)
    if check:assert read(home/'identity.json')==json.loads(json.dumps(report))
    else:(home/'identity.json').write_text(json.dumps(report,indent=1,ensure_ascii=False)+'\n')
    print('audit_e.py 62 parts, 147 pins, two netlists and 14 challenges.')


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]).resolve(),'--check'in sys.argv)
