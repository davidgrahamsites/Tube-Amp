"""Name the stock C_* footprint in the electrical checkpoint before checking graphics."""
from pathlib import Path
from xml.etree import ElementTree as ET
from hashlib import sha256
import json,sys


def stage(home):
    source=home/'E'
    target=home/'electrical'
    target.mkdir(exist_ok=True)
    changed=[]
    for f in sorted(source.glob('*.kicad_sch')):
        s=f.read_text()
        for row in s.splitlines():
            if 'T05_Study:Film_P5_Wide' in row:
                assert row.startswith('(symbol ')
                changed.extend(r for r in ('C1','C10','C11')if f'(property "Reference" "{r}"' in row)
        (target/f.name).write_text(s.replace('T05_Study:Film_P5_Wide','T05_Study:C_Film_P5_Wide'))
    assert sorted(changed)==['C1','C10','C11']
    for f in ('T05_Return.kicad_pro','sym-lib-table','T05_Study.kicad_sym'):
        (target/f).write_bytes((home/f).read_bytes())
    (target/'fp-lib-table').write_text((home/'fp-lib-table').read_text().replace('${KIPRJMOD}/','${KIPRJMOD}/../'))
    print('checkpoint.py','Separate name correction before layout review',changed)


def check(home):
    base=home/'E'
    corrected=home/'electrical'
    def facts(f):
        d=ET.parse(f)
        parts={c.get('ref'):(c.findtext('value'),c.findtext('footprint'),c.find('libsource').get('part'))
               for c in d.findall('components/comp')}
        pins={n.get('name'):sorted(tuple(sorted(j.attrib.items()))for j in n.findall('node'))for n in d.findall('nets/net')}
        return parts,pins
    old,a=facts(base/'request.xml')
    fresh,b=facts(corrected/'request.xml')
    final,c=facts(home/'request.xml')
    assert a==b==c and len(a)==31
    assert fresh==final
    changes={r:[old[r],fresh[r]]for r in old if old[r]!=fresh[r]}
    assert sorted(changes)==['C1','C10','C11']
    for (v,f,p),(u,g,q)in changes.values():
        assert v==u and p==q and f=='T05_Study:Film_P5_Wide'and g=='T05_Study:C_Film_P5_Wide'
    assert all(not x['violations']for x in json.loads((corrected/'erc.json').read_text())['sheets'])
    result=dict(before=sha256((base/'request.xml').read_bytes()).hexdigest(),renamed=changes,
        electrical=sha256((corrected/'request.xml').read_bytes()).hexdigest(),
        drawing=sha256((home/'request.xml').read_bytes()).hexdigest(),
        original_compare='FAIL on three footprint identifiers. Equal pins and nets.',
        pins=sum(map(len,a.values())),nets=len(a),components=len(old))
    (home/'checkpoint.json').write_text(json.dumps(result,indent=1)+'\n')
    print('checkpoint.py',result['pins'],'pin memberships unchanged from original through name correction to final drawing')


if __name__=='__main__':
    mode,path=sys.argv[1:]
    {'stage':stage,'check':check}[mode](Path(path))
