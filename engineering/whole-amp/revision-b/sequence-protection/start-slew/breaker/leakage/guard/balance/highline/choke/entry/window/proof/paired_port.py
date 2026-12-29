"""Repeat the 11 ms simulated test with both observers and two adverse limits."""
from unittest.mock import patch
from loaded import sense
import test_port as t
import sys,json

# Flip the line, winding pair, compliance and shunt capacitance from the first screen.
original=t.net
def dual_net(case):
    fault,c,gain,leak=case
    line=242 if c<0 else 132
    alternate=t.active.e.test.expected(line,9.2 if c<0 else 6.8,88.6075 if c<0 else 65.4925)
    with patch.object(t.active.e.test,'expected',lambda *args:alternate):
        deck=original(case)
    assert deck.count('Rproof_div charge main 601k')==1
    deck='\n'.join(x for x in deck.splitlines()if not x.startswith(('Rproof_div ','Cproof ')))+'\n'
    if fault!='low_compliance':
        old,new=(44,48)if gain<0 else (48,44)
        assert deck.count(f'{old}.0-V(charge,main)')==2
        deck=deck.replace(f'{old}.0-V(charge,main)',f'{new}.0-V(charge,main)')
    deck=sense(deck)
    # Upper resistance makes the one-short voltage higher. Use both corners.
    if c>0:
        deck=deck.replace('598896.5','603103.5')
    return deck

def path(i):
    return t.E/f'dual-{i:03d}.json'

def run(i):
    with patch.object(t,'net',dual_net):
        return t.run(t.specs[i],2.e-6)

if __name__=='__main__':
    assert __debug__
    i=int(sys.argv[1])
    row=run(i)
    out=json.dumps(row,indent=1,allow_nan=False)+'\n'
    if sys.argv[2:]==['--save']:
        path(i).write_text(out)
    assert path(i).read_text()==out
    print(i,row['case'],[round(float(m['span_V'][0]),4) for m in row['marks']])
