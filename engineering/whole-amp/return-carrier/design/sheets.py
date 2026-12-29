"""Produce editable KiCad sheets in scratch space. Candidate writes never touch B1 or the issued board."""
import sys
from pathlib import Path
from unittest.mock import patch
import parts as design
import devices
from devices import eda as k
import plates
import output
import package
import project
from parts import NAME,LIB

CHAPTERS=[
    ('01_equalizer','Input filter and midpoint',plates.filter_page,'Follow JM906 to the two op amp units.'),
    ('02_control','Left input and controls',plates.control,'Check open ENABLE and PLAY contacts.'),
    ('03_legs','Bridge and low winding',output.output,'Follow OUTPL and OUTNL to J3.'),
    ('04_supply','15 V input and bypass',output.supply,'Inspect both bypass paths and pin 33.')]
TITLE='T05    /    Effects return test carrier'


def cover(s):
    s.text(16,18,'RENEGADE    /    LOW-VOLTAGE DEVELOPMENT BOARD',1.68,True)
    s.text(16,27,TITLE,2.60,True)
    s.text(16,36,'HOLD    /    Do not order, fabricate, connect or power this board.',1.58,True)
    s.text(16,42,'Use one staged 15 V source. Keep both contacts and the transformer outside the board.')
    s.text(16,99,'Follow the signal from left to right',1.64,True)
    s.text(16,106,'J1    Signal from JM906     →     U1    Active low-pass filter     →     U2    Left bridge     →     L1 and L2     →     J3    Floating low winding')
    s.text(16,113,'J2    Bench power only.    J4    ENABLE contact.    J5    PLAY contact.    TP4    Fault indication.')
    s.text(16,124,'[TARGET] Keep the high winding and JM907 on the separate return fixture.')
    s.text(16,132,'[TBD-MEASURE] Fit both timing banks and verify control levels before release.')
    s.text(16,140,'Use the carrier review for assumptions, pin drawings and available parts.')


def labeled(self,name,pt,side='R'):
    if name in design.CROSS:return GLOBAL(self,name,pt,side)
    # A local label on a connected wire is a net name. It cannot short into another sheet.
    x=self.point(pt)
    self.nets[name].add(x)
    self.labeled[name].append(x)
    rot={'R':0,'L':180,'U':90,'D':270}[side]
    align='left bottom'if side in ('R','U')else'right bottom'
    self.items.append(f'(label {k.q(name)} (at {k.xy(x)} {rot}) {k.effects(1.17,align)} {self.uuid("local"+str(len(self.items)))})')


GLOBAL=k.Page.label
RAW=k.library
PAPER=k.Page.contents


def contents(self,paper='A4'):
    for ref,row in self.parts.items():
        if row.get('pad_only'):
            for j,line in enumerate(self.items):
                if line.startswith('(symbol ')and f'(property "Reference" "{ref}" 'in line:
                    self.items[j]=line.replace('(in_bom yes)','(in_bom no)')
    s=PAPER(self,paper).replace('2026-12-25','2026-12-26').replace('(rev "B")','(rev "T05-A")')
    assert not any(x in s for x in ('PA340','OUT_8','MAINS_'))
    return s


def draw(folder):
    folder.mkdir(exist_ok=True,parents=True)
    assert not folder.is_relative_to(design.ROOT)and not list(folder.glob('*.kicad_pcb'))
    local=devices.write(folder)
    package.write(folder)
    project.create(folder)
    rows=design.parts()
    def lib(key):return local[key]if key in local else RAW(key)
    with patch.object(k,'library',lib),patch.object(k.Page,'label',labeled),patch.object(k.Page,'contents',contents):
        target,issued=k.build(folder,NAME,TITLE,rows,[item[:3]for item in CHAPTERS],[],
              title_sheet=cover,descriptions=[item[-1]for item in CHAPTERS])
    print('sheets.py',target.name,[(x['page'],x['wires'],x['pins'])for x in issued])


if __name__=='__main__':draw(Path(sys.argv[1]).resolve())
