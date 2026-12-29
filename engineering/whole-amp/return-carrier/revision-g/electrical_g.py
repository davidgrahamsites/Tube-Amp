"""Read back the native netlist, references and every assigned and deliberately open pin."""
from pathlib import Path
from xml.etree import ElementTree as ET
from collections import Counter
import json,sys
from intent_g import target,read,SOURCE,digest,F,NC,EXTERNAL
from package_map import package_map


def readback(home):
    erc=read(home/'erc.json')
    assert len(erc['sheets'])==20 and not erc['ignored_checks']
    assert set(erc['included_severities'])=={'warning','error','exclusion'}
    assert not any(s['violations']for s in erc['sheets'])
    root=ET.parse(home/'request.xml')
    refs={x.get('ref'):x for x in root.findall('components/comp')}
    rows,translated=target()
    assert set(refs)==set(rows)
    for r,x in rows.items():
        comp=refs[r]
        assert all(comp.findtext(k)==x[k]for k in ('value','footprint')),(r,x)
        lib=comp.find('libsource')
        assert lib.get('lib')+':'+lib.get('part')==x['device']
    pins={}
    netlist={}
    for net in root.findall('nets/net'):
        full=net.get('name')
        signal=full.split('/')[-1]
        assert signal not in netlist
        netlist[signal]=full
        for pt in net.findall('node'):
            r,p=pt.get('ref'),pt.get('pin')
            assert (r,p)not in pins
            pins[r,p]=''if full.startswith('unconnected-')else signal
    desired={(r,n):w for r,v in rows.items()for n,w in v['pins'].items()}
    assert desired==pins
    freq=Counter(pins.values())
    assert len(netlist)==189 and freq.pop('')==12
    assert min(freq.values())>=2 and len(freq)==177
    fixed=package_map()
    forward=read(SOURCE)['components']
    check=0
    changes={('RS10B','1'):('RS10_1','IOUT'),('RS10B','2'):('RS10_2','IREF'),
             ('RS10C','1'):('RS10_2','RS10_1'),('RS10C','2'):('RS10_3','IREF'),
             ('RS10D','1'):('RS10_3','IOUT')}
    seen=[]
    for src,row in forward.items():
        if src in EXTERNAL:continue
        r=translated[src]
        for label,net in row['pins'].items():
            pad=fixed[src]['pad'][label]if src in fixed else label
            if src=='D1':pad={'A':'5','K':'6'}[label]
            if (src,pad) in changes:
                old,new=changes[src,pad]
                assert net==old
                seen.append([r,pad,old,new])
                net=new
            assert pins[r,pad]==(''if net in NC else net),(r,pad,src,net)
            check+=1
    assert len(seen)==5 and check==758
    for name,code,value in [('RS10A','C705768','33k'),('RS10C','C394543','5k1')]:
        part=rows[translated[name]]
        assert part['fields']['China code']==code and part['value']==value
    for name in ('RS10B','RS10D','RO10A','RO10B'):
        part=rows[translated[name]]
        assert part['value']=='267' and part['fields']['China code']=='C861265'
        assert part['pins']=={'1':'IOUT','2':'IREF'}
    for r,p,q in [('J1','FX_LV_GAIN_OUT','GND'),('J2','RAW','GND'),('J3','LO_P','LO_N'),
                 ('J4','E_SEND','E'),('J5','Pwire','P_SEND'),('J6','M_SEND','Mwire'),('J7','VP','R1_TOP')]:
        assert (pins[r,'1'],pins[r,'2'])==(p,q)
    assert [pins['U2',str(i)]for i in [4,5,10,11,16,33]]==['GND','GND','LINP','LINN','','GND']
    assert [pins['U5',str(i)]for i in (1,2,5,6,7,8)]==['EN5','OV5','RAW','VP','RAMP','GND']
    chain=['R30','R31','R32','R33','R34','R36','R37']
    assert all(pins[a,'2']==pins[b,'1']for a,b in zip(chain,chain[1:]))
    assert [rows[r]['value']for r in chain]==['100k']*4+['33k']*3
    assert pins['R34','2']=='EN5'and pins['R36','2']=='OV5'and pins['R37','2']=='GND'
    assert all(pins[r,'1']=='RAMP_C'and pins[r,'2']=='GND'and rows[r]['value']=='220n'for r in ('C33','C34'))
    assert all(pins[k,'1']=='VP'and rows[k]['value']=='330u'for k in ('C21','C24','C27','C28'))
    assert all(pins[translated['CA'+c],'1']=='VA'for c in 'ABCDE')
    assert all(pins[ref,'1']=='GND'and pins[ref,'2']=='VP'for ref in ['D3','D4','D5'])
    assert len(list(home.glob('*.kicad_sch')))==20 and len(list((home/'pages').glob('*.svg')))==20
    return dict(version=erc['kicad_version'],sheets=20,ignored_checks=[],erc=0,positions=len(rows),
        pin_functions=len(pins),named_nets=len(freq),source_pin_comparisons=check,led_pin_changes=seen,links=sum(freq.values())-len(freq),
        intentional_open=sorted(r+'.'+p for (r,p),v in pins.items()if not v),source_hash=digest(SOURCE),
        parent_hash=digest(F/'evidence/seal.json'),hold=True,release=False,hardware_verified=False)


if __name__=='__main__':
    assert __debug__
    home=Path(sys.argv[1]).resolve()
    assert home.name=='carrier-g'
    doc=readback(home)
    loc=home/'electrical.json'
    if '--check'in sys.argv:assert read(loc)==doc
    else:loc.write_text(json.dumps(doc,indent=1,allow_nan=False)+'\n')
    print('electrical_g.py',doc)
