"""Represent a single common flux with one original winding as the reference."""
import numpy as np

TAPS=('LPA PA_CORE B_MAIN 10.0','LPB B_MAIN PB_CORE 10.0',
      'LSLOW TAP_CORE 0 0.024242424242424239','LSHIGH SEC_HIGH OT_4 0.0041593424303953937')
COUPLING='KOT LPA LPB LSLOW LSHIGH 1'
L=np.array([float(w.split()[3])for w in TAPS])

def ratios(ref):
    assert ref in (2,3)
    n=np.sqrt(L/L[ref])
    assert np.max(abs(np.outer(n,n)*L[ref]-np.sqrt(np.outer(L,L))))<1.e-14
    return n

def reciprocal(deck,ref=3):
    """Keep the terminals and the four winding orientations. Reflect each source current."""
    assert deck.splitlines().count(COUPLING)==1
    assert all(deck.splitlines().count(w)==1 for w in TAPS)
    assert not any(l.startswith(('ELPA ','ELPB ','ELSLOW ','ELSHIGH ','FLPA ','FLPB ','FLSLOW ','FLSHIGH ')) for l in deck.splitlines())
    assert 'C150 OT_4 NFB_NODE 22p' in deck and 'R150 PRES_STOP PRES_TOP 12k' in deck
    assert 'C22 PI_P1 PI_P2 2.7e-10' in deck
    out=deck.replace(COUPLING+'\n','')
    _,hi,lo,_=TAPS[ref].split()
    for line,ratio in zip(TAPS,ratios(ref)):
        if line==TAPS[ref]:continue
        name,a,b,_=line.split()
        out=out.replace(line,f'E{name} {a} {b} {hi} {lo} {ratio:.17g}\nF{name} {lo} {hi} E{name} {ratio:.17g}')
    return out
