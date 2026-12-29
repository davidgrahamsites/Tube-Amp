"""Keep the trial mounting envelope clear. Route GND around H4. Recheck both HREF windows."""
from pathlib import Path
from unittest.mock import patch
import sys,json
import branch as f
import pitch as p
import string_route as r
sys.path.insert(0,str(p.L/'pair-rules'))
import priority
SITES=((62.86,47.62),(45.38,30.14),(27.52,16.09))
PITCH=(15.24,15.24,11.43)
Y=70.10
SLOTS=((10.5,34.40),(40.,53.))
SYMS=('R_MF0207_1524','R_MF0207_1143')
LANDS=('MF0207_P15_24','MF0207_P11_43')
RATING='MF0207FTE52-1M'
FILES=tuple(f.LAND.with_name(x+'.kicad_mod')for x in LANDS)
RUNS=[
    ('GND','In1.Cu',.35,[(6.875,77.375),(8.45,75.8),(8.45,67.55),(14.25,61.75),(21.75,61.75)]),
    ('GND','In1.Cu',.35,[(32,61.75),(50,61.75)]),
    ('B_PRE','In2.Cu',.50,[(60.25,9.25),(69.25,18.25),(69.25,64),(63.15,Y),(62.86,Y)]),
    ('B_PRE','In2.Cu',.50,[(62.86,Y),(62.86,73.36),(66.875,77.375)]),
    ('B_EARLY','In3.Cu',.50,[(21.75,9.25),(13.925,17.075),(13.925,66.20),(16.09,68.365),(16.09,Y)]),
    ('HREF','In5.Cu',.80,[(32.875,77.375),(37.7,72.55),(37.7,67.9),(40.25,65.35),(40.25,56.5),
          (43.5,53.25),(66.9,53.25),(70.15,56.5),(70.15,66),(74.4,70.25),(82.375,70.25)]),
    (f.MID[0],'F.Cu',.5,[(47.62,Y),(45.38,Y)]),
    (f.MID[1],'F.Cu',.5,[(30.14,Y),(27.52,Y)]),
]

def shape(part=0,placed=False):
    length=PITCH[part]
    index=int(part==2)
    with patch.multiple(f,NAME=LANDS[index],PART=RATING,RAD=.90,PADS=SITES,Y=Y):
        text=f.land(part if placed else None)
    changes=[('15.24',str(length)),('7.62',f'{length/2:g}'),
        ('2.87 -1.8',f'{length/2-3.4:g} -1.3'),('12.37 1.8',f'{length/2+3.4:g} 1.3'),
        ('-1.3 -2.28','-1.06 -1.9'),('16.54 2.28',f'{length+1.06:g} 1.9')]
    for a,b in changes:
        assert a in text,a
        text=text.replace(a,b)
    return text


def sheet(s,sch):
    with patch.multiple(f,KEY=SYMS[0],NAME=LANDS[0],PART=RATING):
        output=(f.schematic if sch else f.symbol)(s)
    row,=[x for x in output.splitlines()if x.startswith('(symbol "')and SYMS[0] in x]
    smaller=lambda x:x.replace(SYMS[0],SYMS[1]).replace(LANDS[0],LANDS[1])
    output=p.one(output,row,row+'\n'+smaller(row))
    if sch:
        last,=[x for x in output.splitlines()if '"R552"'in x]
        output=p.one(output,last,smaller(last))
    return output


def mill():
    items=[]
    for i,(left,right)in enumerate(SLOTS):
        y=72.70
        a,b=y-.65,y+.65
        for k,(kind,xy)in enumerate([('line',[(left,a),(right,a)]),('arc',[(right,a),(right+.65,y),(right,b)]),
                ('line',[(right,b),(left,b)]),('arc',[(left,b),(left-.65,y),(left,a)])]):
            coords=' '.join(f'({role} {x:g} {v:g})'for role,(x,v) in zip(
                ['start','mid','end']if kind=='arc'else ['start','end'],xy,strict=True))
            items.append(f'(gr_{kind} {coords} (stroke (width 0.05) (type default)) (layer "Edge.Cuts") (uuid "{f.uid(f"slot-{i}-{k}")}"))')
    return '\n\t'.join(items)


def copper(s):
    for a,b in [('(at 4.99873 66)','(at 3.7 71.65)'),('(at 6.9 54 90)','(at 6.9 57.78 90)')]:
        s=p.one(s,a,b)
    for seq in [ ('1c5d4ca9-4132-5ac6-a168-f2b92dd3a36a',('6.9 54','6.9 52.35'),('6.9 57.78','6.9 52.35')),
            ('acd0b73f-e381-5b44-82a9-fc6d2ac532df',('6.9 14','17 14'),('6.9 17.78','13.22 17.78')),
            ('9f6dccda-0077-5d31-bb46-dc9dce651ede',('17 14','21.75 9.25'),('13.22 17.78','21.75 9.25'))]:
        s=p.line(s,*seq)
    footprints=[shape(i,True)for i in range(3)]
    with patch.object(r,'RUNS',RUNS),patch.object(f,'land',lambda i:footprints[i]):
        text=r.patch(s)
    ix=text.index('\n\t(gr_line')
    return text[:ix]+'\n\t'+mill()+text[ix:]

def build(root):
    p.stage(root)
    for path,fn in [(p.BOARD,copper),(p.SHEET,lambda s:sheet(s,True)),(p.SYM,lambda s:sheet(s,False))]:
        target=root/path
        target.write_text(fn(target.read_text()))
    for path,i in zip(FILES,(0,2)):
        (root/path).write_text(shape(i))
    dru=root/f.PATHS[3]
    changes,added=priority.apply(p.read(root/f.PATHS[4]),dru.read_text())
    assert 'elevation to plates surface'in added
    dru.write_text(changes)
    f.add_rules(root)
    p.verify()
    (root/'layout.json').write_text(json.dumps(dict(code=dependencies(),rules=added,
        inputs={str(k):p.sha(root/k) for k in (*f.PATHS,*FILES,p.NEW)},release=False),indent=1)+'\n')
    print('mount.py',added,flush=True)


def dependencies():
    return {path.name:p.sha(path)for path in [Path(x.__file__)for x in (p,f,r,priority,priority.rules,priority.domain,priority.spacing)]+[Path(__file__)]}


if __name__=='__main__':
    assert __debug__
    build(Path(sys.argv[1]).resolve())
