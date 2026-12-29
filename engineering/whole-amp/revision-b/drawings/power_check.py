"""Check every numbered pin against the functional map and each assigned library package."""
import json
from pathlib import Path
import sys
from package_check import check
from sources import REV,sha


def expected():
    path=REV/'drawings/power-pins.txt'
    rows={}
    for row in path.read_text().splitlines():
        ref,*signals=row.split()
        assert ref not in rows and signals,ref
        rows[ref]={str(i):('' if net=='-' else net) for i,net in enumerate(signals,1)}
    for i in range(6):
        n=520+4*i
        for j,a,b in [(0,'B_PRE','HREF'),(2,'HREF','GND')]:
            mid='HTR_'+('LOW_' if j else 'UP_')+str(i+1)
            rows[f'R{n+j}']={'1':a,'2':mid}
            rows[f'R{n+j+1}']={'1':mid,'2':b}
    for h in range(1,7):rows['H'+str(h)]={}
    return rows,sha(path)


def study(folder):
    out=check(folder,'power')
    p={r['ref']:r for r in out['parts']}
    rules,signature=expected()
    assert set(p)==set(rules),set(p)^set(rules)
    assert len(p)==224 and sum(len(a['pins']) for a in p.values())==516
    nc=[]
    for k,row in p.items():
        assert rules[k]==row['pins'],(k,rules[k],row['pins'])
        nc.extend(k+'.'+i for i,v in row['pins'].items() if not v)
    assert len(nc)==19
    interfaces=sorted(['JP0'+str(i) for i in range(20,28)]+['JC0'+str(i) for i in range(31,35)])
    parts='C220 C221 C222 C321 C440 L201 R17 R234 R40 R440 R801 R802 R803 R804 U3 U4 U6'.split()
    absent=sorted(r for r in p if not p[r]['package'])
    assert absent==sorted(parts+interfaces),absent
    for ref in 'R501 R502 R544 R545 R546 R547 R548 R549'.split():
        assert p[ref]['mpn']=='FMP200JR-52-220K' and p[ref]['value']=='220k'
        assert p[ref]['package']=='Renegade_Selected:Yageo_FMP200_L9.0_D3.9_P15.24'
    assert p['U7']['value']==p['U7']['mpn']=='LM7915CT/NOPB'
    assert p['U7']['pins']=={'1':'GND','2':'NEG_RAW','3':'-15V'}
    assert p['U7']['package']=='Package_TO_SOT_THT:TO-220-3_Vertical'
    assert all(p[ref]['pins']=={'1':'GND','2':rail} for ref,rail in
               [('C212','NEG_RAW'),('C214','-15V')])
    # TI TLV1805 DBV, pin table 5. Check the opposite input order on pins 3 and 4.
    assert p['U211']['mpn']==p['U211']['value']=='TLV1805DBVR'
    assert p['U211']['pins']==dict(zip('123456','FIVE_TRIP GND FIVE_REF FIVE_SAMPLE GND +12V'.split()))
    for r in ['U301','U302']:
        assert p[r]['mpn']=='SN74LVC1G97DBVR'
    for r in ['R325','R326']:assert p[r]['value']=='22k'
    for i in range(508,516):
        assert p['R'+str(i)]['mpn']=='MFR50SFTE52-200R' and p['R'+str(i)]['value']=='200'
    for i in range(24):assert p['R'+str(520+i)]['value']=='100k'
    for i in range(243,249):assert p['C'+str(i)]['mpn']=='CL32B106KBJNNNE'
    for r,v in [('R240','232k'),('R245','287k'),('R247','4.99k'),('C321','220n'),('R341','820'),('R342','2.2k')]:
        assert p[r]['value']==v
    for r in 'C505 R35 R506 R507 D205 D206 D207 D209 U801 U802'.split():assert r not in p
    out.update(unassigned=absent,interfaces=interfaces,pin_map_sha256=signature,open_pins=sorted(nc),
       scope='All 516 pin assignments, including 19 unused pins. Numbered contacts of assigned library packages only. No board, release, fit, insulation or thermal approval.')
    (REV/'evidence/power-packages.json').write_text(json.dumps(out,ensure_ascii=False,indent=1,allow_nan=False)+'\n')
    print(len(p),len(out['packages']),'library packages,',len(p)-len(absent),'assigned,',len(parts),'open devices,',len(interfaces),'interfaces,',len(nc),'unused pins')


if __name__=='__main__':study(Path(sys.argv[1]))
