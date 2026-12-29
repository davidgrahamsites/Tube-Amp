"""Define a proposed U10 resistor network against the K references. Never edit a board."""
from decimal import Decimal
from physical import KROOT
from led import analyze


def supplement(k,rows,reference):
    book={r['code']:r for r in rows}
    assert k['U10']['pins']=={'1':'ISET','2':'IOUT','3':'VP'}
    assert k['K1']['pins']['1']=='LED1'
    assert [(k['K'+str(i)]['value']) for i in range(1,5)]==['AQY212GS']*2+['AQY221N2SX']*2
    assert all('R'+str(i) not in k for i in range(229,259))
    assert all(k['R'+str(i)]['pins']=={'1':'IOUT','2':'IREF'} for i in (166,167,189,191))
    assert all(k['R'+str(i)]['fields']['China code']=='C705736' for i in range(158,166))
    group={}
    old=Decimal(0)
    new=Decimal(0)
    specs={1000:'C110776',5100:'C394543',10000:'C95204',22000:'C469656',33000:'C705768'}
    def select(i,g,r,n1,n2):
        nonlocal old,new
        ref='R'+str(i)
        code=specs[r]
        part=book[code]
        previous=k.get(ref,{}).get('fields',{}).get('China code','')
        price=Decimal(str(part['display_CNY']))
        if previous:old+=Decimal(str(book[previous]['display_CNY']))
        new+=price
        footprint=k[part['refs'].split()[0]]['footprint']
        assert '0603' in footprint
        assert ref not in group
        group[ref]=dict(group=g,ohm=r,code=code,mpn=part['mpn'],footprint=footprint,
                pad1=n1,pad2=n2,old_code=previous,display_CNY=str(price),approved_quantity=0)
    select(188,'SET',22000,'ISET','RS10_1')
    select(190,'SET',5100,'RS10_1','IREF')
    for i in [166,167,189,191,*range(229,247)]:
        select(i,'OUT',1000,'IOUT','IREF')
    for i in [*range(158,166),*range(247,257)]:
        select(i,'limiter',10000,'IREF','LED1')
    select(257,'limiter',22000,'IREF','LED1')
    select(258,'limiter',33000,'IREF','LED1')
    added=sum(not x['old_code'] for x in group.values())
    assert added==30 and len(group)==44
    pcb=(KROOT/'revision-k/board/T05_Return.kicad_pcb').read_text()
    shape=pcb.split('(footprint "Resistor_SMD:R_0603_1608Metric"',1)[1].split('\n\t(footprint',1)[0]
    assert '(start -1.48 -0.73)' in shape and '(end 1.48 0.73)' in shape
    return dict(**analyze(group,reference),part_count=len(group),additional_positions=added,
        additional_courtyard_mm2=2.96*1.46*added,old_CNY=str(old),replacement_CNY=str(new),
        additional_CNY=str(new-old),positions=group)
