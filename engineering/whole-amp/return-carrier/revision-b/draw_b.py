"""Draw the electrical revision in staging. Preserve all five original sheet identities."""
from pathlib import Path
from unittest.mock import patch
import sys
from population import D,base,check,contract,read
import sheets as prior
import plates
from parts import G

CONTENTS=prior.contents
COVER=prior.cover


def title(self,paper='A4'):
    s=CONTENTS(self,paper)
    assert '(rev "T05-A")'in s
    return s.replace('(rev "T05-A")','(rev "T05-B")')


def control(s):
    plates.control(s)
    s.part('R15',75,92,legend=(78,92,'left'))
    s.net('MUTE',(75,87),'R15.1')
    s.net(G,'R15.2',(75,98))
    s.label(G,(75,98))
    s.part('R16',152,55,legend=(155,55,'left'))
    s.net('MODE_BD',(152,51),'R16.1')
    s.net(G,'R16.2',(152,59))
    s.label(G,(152,59),'L')
    s.text(16,146,'[TARGET] R15 and R16 limit stored charge. Check the 50 µs fall and cable capacitance separately.')


def equalizer(s):
    plates.filter_page(s)
    s.text(16,149,'[TARGET] Include stray capacitance. Fit Cf to 1,200 pF and Cg to 784.0 pF. Measure each total.')


def cover(s):
    COVER(s)
    s.text(16,146,'T05-B    Check the revised 5.10 kΩ divider and the two local shunts. Keep the high winding off this board.')


def run(home):
    rows=contract()
    assert read(home/'intent.json')==check(rows)
    plan=[(f,name,{'01_equalizer':equalizer,'02_control':control}.get(f,fn),desc)for f,name,fn,desc in prior.CHAPTERS]
    with patch.object(prior,'CHAPTERS',plan),patch.object(prior,'cover',cover),patch.object(prior,'contents',title),\
         patch.object(base,'parts',return_value=rows):
        prior.draw(home)


if __name__=='__main__':run(Path(sys.argv[1]).resolve())
