"""Change only the identified conductors. Keep the cross-section of each parent path."""
from pathlib import Path
import re,sys,json
import branch as f
import pitch as p
REMOVE=[
    ["70038bcd-05cb-5049-a180-f66faa33e978","GND","In1.Cu","6.875 77.375","6.875 76.625"],
    ["7fb96462-4139-5ac9-bb6f-034e58c71a00","GND","In1.Cu","6.875 76.625","21.75 61.75"],
    ["8768d76c-c8b0-51b1-840e-305227abfd72","GND","In1.Cu","36.875 66.625","45.125 66.625"],
    ["98f3b351-7932-5511-98dd-4246a85ed47f","GND","In1.Cu","45.125 66.625","50 61.75"],
    ["ebb5df45-77c8-5ecd-acf7-1150c81fc0d5","GND","In1.Cu","32 61.75","36.875 66.625"],
    ["39f0103e-3d88-5304-9aa4-ff35aa57afaa","B_PRE","F.Cu","35.5 53.75","23 53.75"],
    ["ab5ccf2d-00cf-513b-9de8-400f02e690bd","B_PRE","F.Cu","23 53.75","14.25 45"],
    ["fbf1e61e-814d-5fe3-b55b-a311687196f9","B_PRE","F.Cu","42.125 60.375","35.5 53.75"],
    ["841d7b95-bf00-5aaf-96e9-d82bc0c00382","B_PRE","F.Cu","42.125 60.375"],
    ["389acaf3-41f6-5c81-afe0-9173b1a6d783","B_PRE","In2.Cu","42.125 64.875","42.125 60.375"],
    ["6879c95b-7082-5e60-b0df-96da8e53e376","B_PRE","In2.Cu","48.625 71.375","42.125 64.875"],
    ["840aff07-bab3-5051-9fe4-0a8f8bc23d35","B_PRE","In2.Cu","56.125 77.375","50.125 71.375"],
    ["fd3165c1-257c-587f-b2e0-df121db8e0a5","B_PRE","In2.Cu","50.125 71.375","48.625 71.375"],
    ["4c7cc091-394b-5864-b270-e8531b033cb0","HREF","In5.Cu","82.375 70.25","40 70.25"],
    ["b2effe20-e6a9-51ca-942f-71e12c36a0e9","HREF","In5.Cu","40 70.25","32.875 77.375"],
]
# Inner traces pass through the ground pad gaps. Retain the existing 0.35, 0.50 and 0.80 mm widths.
RUNS=[
    ('GND','In1.Cu',.35,[(6.875,77.375),(2.55,73.05),(2.55,63.55),(4.35,61.75),(21.75,61.75)]),
    ('GND','In1.Cu',.35,[(32,61.75),(50,61.75)]),
    ('B_PRE','In2.Cu',.50,[(60.25,9.25),(69.25,18.25),(69.25,64),(63.25,70),(62.79,70)]),
    ('B_PRE','In2.Cu',.50,[(62.79,70),(62.79,73.29),(66.875,77.375)]),
    ('B_EARLY','In3.Cu',.50,[(21.75,9.25),(14.6,16.4),(14.6,57.4),(10.9,61.1),(10.9,70)]),
    ('HREF','In5.Cu',.80,[(32.875,77.375),(36.7,73.55),(36.7,68.3),(40.25,64.75),(40.25,56.5),
          (43.5,53.25),(66,53.25),(69.25,56.5),(69.25,66),(73.5,70.25),(82.375,70.25)]),
    (f.MID[0],'F.Cu',.5,[(47.55,70),(44.79,70)]),
    (f.MID[1],'F.Cu',.5,[(29.55,70),(26.14,70)]),
]


def new_routes():
    items=[]
    for net,side,width,points in RUNS:
        for a,b in zip(points,points[1:]):
            dx,dy=(abs(x-y)for x,y in zip(a,b))
            assert (dx==0 or dy==0 or abs(dx-dy)<1e-6) and a!=b
            items.append(f'(segment (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (width {width}) (layer "{side}") '+
                  f'(net "{net}") (uuid "{f.uid(repr((net,side,a,b)))}"))')
    return '\n\t'.join(items)


def patch(text):
    entries={}
    for part in re.findall(r'\n\t\((?:segment|via)[\s\S]*?\n\t\)',text):
        key=re.search(r'\(uuid "(.*?)"',part)[1]
        assert key not in entries
        entries[key]=part
    for uid,net,side,*coords in REMOVE:
        segment=entries[uid]
        assert f'(net "{net}")'in segment and side in segment
        assert re.findall(r'\((?:start|end|at) (.*?)\)',segment)==coords
        text=p.one(text,segment,'')
    ix=text.index('\n\t(footprint "')
    text=text[:ix]+''.join('\n\t'+f.land(i)for i in range(3))+text[ix:]
    ix=text.index('\n\t(segment')
    return text[:ix]+'\n\t'+new_routes()+text[ix:]


def apply(root):
    assert root.is_absolute() and root.parts[-4:]==('engineering','whole-amp','revision-b-layout','early-feed')
    assert p.L.parents[2] not in root.parents and root.resolve()==root
    assert p.read(root/'origin.json')['initial']==p.sha(root/p.BOARD)
    assert not (root/f.LAND).exists()
    for file,transform in [(p.BOARD,patch),(p.SHEET,f.schematic),(p.SYM,f.symbol)]:
        path=root/file
        content=transform(path.read_text())
        assert content.count('R552')>=1 or file==p.SYM
        path.write_text(content)
    (root/f.LAND).write_text(f.land())
    f.add_rules(root)
    (root/'string.json').write_text(json.dumps(dict(
        code={k.name:p.sha(k)for k in (Path(__file__),Path(p.__file__),Path(f.__file__))},
        raw_board=p.sha(root/p.BOARD),release=False),indent=1)+'\n')
    p.verify()


if __name__=='__main__':
    assert __debug__
    dest=Path(sys.argv[1]).resolve()
    p.stage(dest)
    apply(dest)
    print('string_route.py staged R550, R551, R552 on Power and Control')
