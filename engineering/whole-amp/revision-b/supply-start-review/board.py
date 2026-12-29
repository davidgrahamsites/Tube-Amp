"""Check the exact B1 board before reusing the coupled supply model."""
from hashlib import sha256
from pathlib import Path
import re
import json

HERE=Path(__file__).resolve().parent
REV=HERE.parent
WHOLE=REV.parent
E=HERE/'evidence'
BOARD=WHOLE/'revision-b-layout/mated-review/power/PowerControl_B.kicad_pcb'
CACHE=Path.home()/'Library/Caches/RenegadeEngineering/current/model'
digest=lambda p:sha256(p.read_bytes()).hexdigest()


def check():
    assert digest(BOARD).startswith('4bf7a5ee38d1')
    parts={}
    for f in BOARD.read_text().split('(footprint "')[1:]:
        ref=re.search(r'\(property "Reference" "([^"]+)"',f)[1]
        val=re.search(r'\(property "Value" "([^"]+)"',f)[1]
        parts[ref]=(val, re.findall(r'\(net "([^"]+)"',f.split('\n\t)')[0]))
    inspected={}
    def verify(ref,value,nets):
        v,n=parts[ref]
        assert v==value and set(n)==set(nets.split()),(ref,v,n)
        inspected[ref]=[v,n]
    for leg,a,b in [('A',3,4),('B',5,6)]:
        verify(f'D{a}','BY255P',f'HV_{leg} HV_MID_{leg}')
        verify(f'D{b}','BY255P',f'HV_MID_{leg} B_RECT')
    for r in (29,30): verify(f'C{r}','56u 600V','B_RAW GND')
    for r,n in [(26,'B_SCREEN'),(25,'B_PRE'),(13,'B_PRE'),(12,'B_EARLY')]:
        verify(f'C{r}','50u 600V',n+' GND')
    for r,n in [(27,'BIAS_FILTER'),(28,'BIAS_RAW'),(440,'BIAS_STORE')]:
        verify(f'C{r}','10u',n+' GND')
    for r in (510,511): verify(f'D{r}','UF4007','B_SCREEN B_RAW')
    for i,(a,b) in enumerate([('BIAS_ADJ','BIAS_OUT'),('BIAS_DUAL','BIAS_OUT'),('BIAS_START','BIAS_DUAL')]):
        verify(f'D{440+i}','BAV21',f'{a} {b}')
    for arm,ids in [('A',[501,544,545,502]),('B',[546,547,548,549])]:
        nodes=['B_RAW']+[f'BLEED_{arm}{k}' for k in (1,2,3)]+['GND']
        for i,r in enumerate(ids):verify(f'R{r}','220k',' '.join(nodes[i:i+2]))
    for k in range(6):
        nodes=['B_PRE',f'HTR_UP_{k+1}','HREF',f'HTR_LOW_{k+1}','GND']
        for j in range(4):verify(f'R{520+4*k+j}','100k',' '.join(nodes[j:j+2]))
    return dict(board=str(BOARD.relative_to(WHOLE)),sha256=digest(BOARD),checked=inspected)


if __name__=='__main__':
    print('board.py checked',len(check()['checked']))
