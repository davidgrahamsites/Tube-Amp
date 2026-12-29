"""Rebase the preamp pass stage. Preserve both current returns and all device laws."""
import re

START = '.subckt PREPASS IN OUT'
END = '.ends PREPASS'
MODES = ('direct', 'directflip', 'floating')


def local(deck, mode):
    """Let PRE be local zero. The input and physical ground are both ports."""
    assert mode in MODES
    assert deck.count(START) == deck.count(END) == 1
    front, rest = deck.split(START)
    body, back = rest.split(END)
    assert body.count('RLOW ADJ 0 48890') == 1
    # The vendor circuits already have local reference nodes. Leave them intact.
    prefix, vendor = body.split('.func if(c,a,b)')
    middle, suffix = vendor.split('.ends ATL_FLOAT')
    before = prefix + suffix
    assert [s for s in before.splitlines() if s and s[0].upper() in 'RCLVIDM' and
            '0' in s.split()[1:3]] == ['RLOW ADJ 0 48890']
    assert before.count('V(OUT,ADJ)') == 1 and before.count('V(REGIN,OUT)') == 2

    def change(block):
        block = block.replace('RLOW ADJ 0 48890', 'RLOW ADJ below 48890')
        block = re.sub(r'\bOUT\b', '0', block.replace('V(OUT,ADJ)', '(-V(ADJ))'))
        if mode != 'floating':
            for suffix in ('', '2'):
                line = f'XREF{suffix} GREF{suffix} REF{suffix} 0 ATL_FLOAT'
                block = block.replace(line, line.replace('ATL_FLOAT', 'ATL431A_TRANS'))
        return block

    new = change(prefix) + '.func if(c,a,b)' + middle + '.ends ATL_FLOAT' + change(suffix)
    assert new.count('0 ATL431A_TRANS') == (1 if mode == 'floating' else 3)
    head = '.subckt PREPASS pin pout\n'
    for ref, name in [('pin', 'IN'), ('0', 'below')]:
        outer, inner = f'{ref} pout', f'{name} 0'
        if mode == 'directflip':
            outer, inner = inner, outer
        head += f'Ecopy{name} {inner} {outer} 1\nFfeed{name} {outer} Ecopy{name} -1\n'
    return front + head + new + END + back
