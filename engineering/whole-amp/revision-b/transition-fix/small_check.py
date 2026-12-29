"""Fixed-side numerical cross-check of the extracted half-all filter before any carrier model."""
import front
Q=front.MODEL/'t05-d/half-all/board-pulses/half-all-heavier-1.cir'


def deck(own=True):
    text=Q.read_text()
    t=text[text.index('.include "'+str(front.OPA)):text.index('* Divider replaced')]
    t='\n'.join(row for row in t.splitlines() if not row.startswith(('RBLEED ','VMON ')))
    t=t.replace('Xmid eqref ','R17eq eqref bias5 10k\nXmid bias5 ')
    if own:t=t.replace('Veqsense eqv pos15 0','Veqsense eqv 0 15')
    return ('E DC pilot\n'+t+'\n.nodeset v(bias5)=7.5 v(signal)=0 v(tip)=0 v(input6)=0 v(invlow)=0 v(low)=0\n.end')
