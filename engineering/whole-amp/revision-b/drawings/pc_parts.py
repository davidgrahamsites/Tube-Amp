"""Retain part identities when they agree. Never convert an interface symbol to a stocked connector."""
from pathlib import Path
import json
from sources import REV

TRIAL=[
 ('R544 R545 R546 R547 R548 R549','FMP200JR-52-220K'),
 ('R508 R509 R510 R511 R512 R513 R514 R515','MFR50SFTE52-200R'),
 ('U4 U6','LT3086IT7#PBF'), ('C321','82CL0125'),
 ('U301 U302','SN74LVC1G97DBVR'),('U210','TPS26601RHFR'),('U211','TLV1805DBVR'),('U212','LM4040A25IDBZR'),
 ('R323','TNPW080530K1BXEN'),('R324','TNPW080510K0BYEN'),('R325 R326','MFR50SFTE52-22K'),('R343 R344','CRCW1210820RFKEA'),
 ('D343','SMBJ18A'),('C223 C354 C355','CC0805KRX7R9BB104'),
 ('C220','MKS2B041001C00JI00'),('C222','MAL218597501E3'),('L201','XGL6060-471MEC'),
 ('C241 C242','50YXJ22M5X11'),('C243 C244 C245 C246 C247 C248','CL32B106KBJNNNE'),
 ('Q201','FQP30N06L'),('Q202','2N7002P'),('R225','WSL2512R3300FEA'),
 ('D210 D211','B340LA-13-F'), ('D212 D440 D441 D442','BAV199,215'),('D213','1N4007RLG'),
 ('R440','HVR3700002204FR500'),('R441','MFR50SFTE52-100K'),('C440','NFA200VB10M8*11.5_LO'),
 ('D510 D511','US1M-13-F'),
 (' '.join(f'R{i}' for i in range(520,544)),'MFR50SFTE52-100K')]

# Require value and package agreement at each thin film location. Verify the actual supplier code.
CHIP={220:'76K8',221:'10K',222:'105K',223:'10K',224:'26K7',226:'27K4',227:'11K7',228:'10K',229:'8K2',
      230:'100R',231:'100K',232:'100R',233:'100K',240:'232K',241:'10K',242:'11K',243:'1K8',244:'976R',
      245:'287K',246:'13K3',247:'4K99'}


def select(c):
    previous=json.loads((REV/'evidence/positions.json').read_text())['positions']
    by_ref={v['ref']:v['trial'] for v in previous if v['board']=='PowerControl' and v['trial'] and v['ref'] in c.parts}
    for refs,mpn in TRIAL:
        for ref in refs.split():
            assert ref in c.parts and (ref not in by_ref or ref in ('C321','R508','R509'))
            by_ref[ref]=mpn
    for n,code in CHIP.items():
        ref='R'+str(n)
        assert c.parts[ref]['footprint']=='Resistor_SMD:R_0603_1608Metric'
        value=code.replace('K','.') if 'K' in code else code.rstrip('R')
        basic=float(value)*(1000 if 'K' in code else 1)
        marked=c.parts[ref]['value']
        assert abs(float(marked.rstrip('k'))*(1000 if 'k' in marked else 1)-basic)<1e-7,(ref,code,marked)
        by_ref[ref]='RT0603BRD07'+code+'L'
    for ref,p in c.parts.items():
        if ref.startswith(('H','JP')) or (ref.startswith('JC') and ref not in by_ref):continue
        if ref in by_ref:
            msg='Candidate only. Check grade, fit, temperature and availability.'
            p['fields']={'MPN':by_ref[ref],'Review':msg}
        else:
            p['fields']={'Review':'Open rating and body check. Do not order.'}
        if ref in c.source:
            c.changes.append((ref,'Record the trial part or a named hold.'))
