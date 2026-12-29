"""Compare native XML and symbol instances to the separate electrical contract."""
from pathlib import Path
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import xml.etree.ElementTree as ET
import sys,json
import protected

D=protected.D
sys.path.insert(0,str(D/'design'))
from devices import eda as ed
import parts

def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def normalized(doc,expected):
    items={}
    names=set()
    for c in doc.findall('components/comp'):
        ref=c.get('ref')
        spec=expected[ref]
        assert ref not in items
        device=c.find('libsource')
        fields={f.get('name'):f.text or ''for f in c.findall('fields/field')}
        omit={q.get('name') for q in c.findall('property')}
        assert 'exclude_from_board'not in omit and 'dnp'not in omit
        row=dict(value=c.findtext('value'),device=device.get('lib')+':'+device.get('part'),
            footprint=c.findtext('footprint'),fields={k:fields[k]for k in spec['fields']},
            pad_only='exclude_from_bom'in omit,pins={})
        items[ref]=row
    assert set(items)==set(expected)
    for n in doc.findall('nets/net'):
        full=n.get('name')
        assert full not in names
        names.add(full)
        name=full.split('/')[-1]
        for p in n.findall('node'):
            r,k=p.get('ref'),p.get('pin')
            assert k not in items[r]['pins']
            if full.startswith('unconnected-'):
                assert len(n)==1 and p.get('pintype').endswith('+no_connect')
                assert (r,k)==('U2','16')
                name=''
            else:
                assert '+no_connect'not in p.get('pintype')
                if name in parts.CROSS:assert full==name
                else:assert full.startswith('/')and full.count('/')==2
            items[r]['pins'][k]=name
    for r in items:
        assert expected[r]==items[r],(r,expected[r],items[r])
    assert len(names)==31
    return items


def symbols(folder):
    out={}
    for f in sorted(folder.glob('*.kicad_sch')):
        root=ed.parse(f.read_text())
        tables=ed.child(root,'lib_symbols')
        defs={c[1]:c for c in ed.children(tables,'symbol')}
        identities={}
        for c in ed.children(root,'symbol'):
            key=ed.child(c,'lib_id')[1]
            ref=ed.child(c,'property')[2]
            unit=ed.child(c,'unit')[1]
            pins=sorted(p[1]for p in ed.children(c,'pin'))
            assert pins==sorted(p[0]for p in ed.pin_positions(defs[key],int(unit),0,0,0))
            flags={k:ed.child(c,k)[1]for k in ('dnp','in_bom','on_board')}
            assert (ref,unit)not in identities
            identities[ref,unit]=(key,pins,flags,[(p[1],p[2])for p in ed.children(c,'property')])
        aliases=Counter((q[0],q[1])for q in root[1:] if isinstance(q,list) and q[0]in
             ('label','global_label','hierarchical_label'))
        entry=dict(aliases=sorted(aliases.items()),units=sorted(identities.items()),nc=len(ed.children(root,'no_connect')),
            subpages=[[ed.child(x,'uuid')[1],[(j[1],j[2])for j in ed.children(x,'property')]]for x in ed.children(root,'sheet')],
            pins={n:sha256(ed.serialize(v).encode()).hexdigest()for n,v in defs.items()})
        out[f.name]=entry
    assert len(out)==5 and sum(x['nc']for x in out.values())==1
    return out


def challenges(doc,expected):
    # Mutate scratch XML in memory. Reject an open, a short, an altered endpoint,
    # an extra pin, a changed part field, a lost NC, a hierarchy change and a hidden omission.
    def bad(mode):
        tree=deepcopy(doc)
        pad=tree.find("./nets/net/node[@ref='C13']")
        src=next(v for v in tree.findall('nets/net')if pad in list(v))
        other=next(q for q in tree.findall('nets/net')if q.get('name')=='GND')
        if mode=='open':src.remove(pad)
        elif mode=='short':src.remove(pad);other.append(pad)
        elif mode=='duplicate':other.append(pad)
        elif mode=='unit':pad.set('pin','99')
        elif mode=='field':tree.find("./components/comp[@ref='U2']/fields/field").text='X'
        elif mode=='lost_nc':tree.find("./nets/net/node[@pin='16']").set('pintype','bidirectional')
        elif mode=='scope':other.set('name','/Wrong/GND')
        elif mode=='exclude':ET.SubElement(tree.find("./components/comp[@ref='U1']"),'property',name='exclude_from_board')
        elif mode=='harmless':
            nc=tree.find("./nets/net/node[@pin='16']")
            next(v for v in tree.findall('nets/net')if nc in list(v)).set('name','unconnected-scratch')
        else:raise KeyError(mode)
        try:normalized(tree,expected)
        except AssertionError:return True
        return False
    modes=['open','short','duplicate','unit','field','lost_nc','scope','exclude','harmless']
    assert [bad(k) for k in modes]==[True]*8+[False]
    return modes


def run(folder):
    expected=parts.native_map(parts.parts())
    previous=deepcopy(expected)
    for r in ("C1","C10","C11"):
        assert previous[r]["footprint"]=="T05_Study:C_Film_P5_Wide"
        previous[r]["footprint"]="T05_Study:Film_P5_Wide"
    for x in [folder/'E',folder]:
        assert all(not q['violations']for q in json.loads((x/'erc.json').read_text())['sheets'])
        current=ET.parse(x/'request.xml')
        ref=expected if x==folder else previous
        assert normalized(current,ref)==ref
    before,after=symbols(folder/'E'),symbols(folder)
    # The native C_* symbol filter requires a C_ prefix on the three identical film lands.
    original=json.dumps(before,sort_keys=True)
    assert original.count('T05_Study:Film_P5_Wide')==3
    assert original.replace('T05_Study:Film_P5_Wide','T05_Study:C_Film_P5_Wide')==json.dumps(after,sort_keys=True)
    trials=challenges(current,expected)
    result=dict(components=expected,renamed_footprints={r:previous[r]["footprint"]for r in ("C1","C10","C11")},schematic_hashes={x.name:digest(x)for x in folder.glob('*.kicad_sch')},
        baseline_hashes={x.name:digest(x)for x in (folder/'E').glob('*.kicad_sch')},symbol_anchors=after,
        checks=trials,pin_count=sum(len(q['pins'])for q in expected.values()),no_connect=['U2.16'],
        xml_sources={r:digest(folder/r/'request.xml')for r in ['E','.']},
        status='Physical pins, local and global labels, symbol units, population and fields agree.',
        release=False,hardware_verified=False)
    (folder/'identity.json').write_text(json.dumps(result,ensure_ascii=False,indent=1)+'\n')
    print('pin_audit.py',len(expected),'parts',result['pin_count'],'pins',len(trials),'challenges')


if __name__=='__main__':run(Path(sys.argv[1]))
