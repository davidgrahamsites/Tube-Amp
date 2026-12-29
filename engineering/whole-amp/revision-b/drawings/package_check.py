"""Check real package files, connector identity, regulator returns and K3 protection with no board edit."""
from pathlib import Path
import sys
import json
from sources import KPY,APP,REV,execute,sha
from library_links import HOMES
from accept import exported,normalized


def location(k):
    lib,name=k.split(':',1)
    return str(HOMES.get(lib,APP/f'SharedSupport/footprints/{lib}.pretty')/(name+'.kicad_mod'))


def check(folder,tag):
    manifest=REV/'evidence'/(tag+'-schematic.json')
    summary=json.loads(manifest.read_text())
    name=Path(summary['observed']['source']).stem
    xml=folder/(name+'.xml')
    parts,unused=exported(xml)
    assert summary['checks']['unconnected']==unused
    assert sha(folder/(name+'-observed.json'))==summary['checks']['after']
    assert len(parts)==summary['observed']['components']
    observed=json.loads((folder/(name+'-observed.json')).read_text())
    assert normalized(parts)==observed,'Stale export. Complete the electrical check before reading physical packages.'
    assert set(summary['packages'])=={r['footprint'] for r in parts.values() if r['footprint']}
    paths={k:location(k) for k in summary['packages']}
    for key,path in paths.items():assert sha(Path(path))==summary['packages'][key]
    source=folder/(name+'-libraries.json')
    output=folder/(name+'-pads.json')
    source.write_text(json.dumps(paths,ensure_ascii=False))
    print(execute([KPY,'-B',REV/'drawings/package_reader.py',source,output]),flush=True)
    shapes=json.loads(output.read_text())
    rows=[]
    for ref,part in sorted(parts.items()):
        key=part['footprint']
        if tag=='reverb':assert key,ref
        if key:
            geom=shapes[key]
            assert {x['number'] for x in geom if x['number']}==set(part['pins']),(ref,geom)
        rows.append(dict(ref=ref,value=part['value'],package=key,pins=part['pins'],mpn=part['fields'].get('MPN',''),hold=part['fields'].get('Review','')))
    return dict(hardware_verified=False,issue_hash=sha(manifest),parts=rows,packages=shapes)


def reverb(folder):
    out=check(folder,'reverb')
    p={r['ref']:r for r in out['parts']}
    def pins(ref,names):
        assert {str(i):n for i,n in enumerate(names.split(),1)}==p[ref]['pins'],ref
    pins('JR2','TANK_IN DRIVE_REF')
    pins('JR3','TANK_OUT PICKUP_REF')
    pins('NT630','DRIVE_REF GND PICKUP_REF')
    pins('JR6','+15V GND -15V +12V COIL_REV')
    pins('JR7','VREF5 GND WET_PWM WET_ENABLE')
    pins('U632','GND GND VREF5 LEVEL_SOURCE VREF5 WET_PWM')
    pins('U633','LEVEL_SLOW GND LEVEL_FAST WET_TARGET VREF5 WET_ENABLE')
    pins('R648','VREF5 LEVEL_FAST')
    pins('R647','LEVEL_SOURCE LEVEL_SLOW')
    pins('C632','WET_TARGET GND')
    pins('Q632','BIAS_BASE BIAS_E BIAS_ABC')
    pins('U11','REC_OUT REC_FB REC_IN -15V GND OTA_IO WET_BUF +15V')
    pins('R616','OUT_BUF OUT_AC')
    pins('D341','+12V CATCH_TOP')
    pins('R680','CATCH_TOP CATCH_MID')
    pins('R681','CATCH_MID COIL_REV')
    assert p['K3']['pins']=={'1':'+12V','16':'COIL_REV','4':'WET_MUTE','6':'GND','13':'WET_AC','11':'GND','8':'','9':''}
    for x,val in [('R601','1.37M'),('R616','560'),('R680','820'),('R681','820'),('R648','1.8k'),('R647','47k'),('C632','1u')]:
        assert p[x]['value']==val
    for ref,v in {'DRIVE_REF':{'C610.2','C611.1','C616.2','C617.1','JR2.2','R603.2','NT630.1'},
               'PICKUP_REF':{'JR3.2','R606.2','R607.2','NT630.3'}}.items():
        assert v=={r+'.'+n for r,a in p.items() for n,net in a['pins'].items() if net==ref}
    checks=[]
    for ref,pitch,hole in [('JR2',2.5,(.9,1.)),('JR3',2.,(.7,.8)),('JR7',2.,(.7,.8)),('JR6',2.54,(.97,1.07)),
                   ('R616',15.24,(.8,1.)),('R601',10.16,(.7,.95)),('C632',5.,(.75,1.1))]:
        loc=sorted(out['packages'][p[ref]['package']],key=lambda z:z['number'])
        drills={z['hole_mm'][0] for z in loc}
        assert len(drills)==1 and all(z['hole_mm'][0]==z['hole_mm'][1] for z in loc)
        drill,=drills
        assert hole[0]<=drill<=hole[1],(ref,drill)
        assert all(abs(z['at_mm'][0]-i*pitch)<1.e-5 and z['at_mm'][1]==0 for i,z in enumerate(loc)),(ref,loc)
        checks.append(dict(ref=ref,pitch_mm=pitch,hole_mm=drill,span_mm=loc[-1]['at_mm'][0],
            check_window_mm=hole,source='Header drawing' if ref.startswith('JR') else 'Development screen only'))
    assert len(p)==94 and sum(len(a['pins']) for a in p.values())==245
    out.update(seats=checks,scope='Compare the KiCad symbol pins with the candidate packages. Check the connector, return, charge and coil paths separately. A nominal drill does not guarantee finished fit. Keep all installation and power tests open.')
    (REV/'evidence/reverb-packages.json').write_text(json.dumps(out,indent=1,ensure_ascii=False)+'\n')
    print('Accepted',len(p),'positions',len(checks),'pitch and hole checks')


if __name__=='__main__':reverb(Path(sys.argv[1]))
