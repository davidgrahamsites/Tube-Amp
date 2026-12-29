"""Generate the three-resistor backup string, its sheet and local library. No live board changes."""
import re,json
from uuid import uuid5,NAMESPACE_URL
from pathlib import Path
import pitch as p
STEM=Path('power/PowerControl_B')
SHEET_ID='385d4e89-e050-5ff8-868e-2b9ae348dd71'
SHEET_NAME='04    Screen and preamp filters'
NAME='MFR1WS_P15_24'
PART='MFR1WSFTE52-1M'
KEY='R_MFR1WS'
LOCALS=('EARLY_A','EARLY_B')
MID=tuple('/'+SHEET_NAME+'/'+x for x in LOCALS)
NETS=('B_PRE',*MID,'B_EARLY')
REFS=('R550','R551','R552')
PADS=((62.79,47.55),(44.79,29.55),(26.14,10.90))
Y=70.
RAD=.95
PATHS=(p.SYM,p.SHEET,p.BOARD,STEM.with_suffix('.kicad_dru'),STEM.with_suffix('.kicad_pro'))
LAND=p.NEW.with_name(NAME+'.kicad_mod')
REVIEW='Trial only. Check body, lead bend, hot resistance and discharge before release.'


def uid(name):
    return str(uuid5(NAMESPACE_URL,'renegade/power/early/3M/'+name))


def land(placed=None):
    placement=placed is not None
    if placement:
        x=PADS[placed][0]
        r=REFS[placed]
        suffix=f'(uuid "{uid(r+"/part")}") (at {x} {Y} 180)'
        path=f'(path "/{SHEET_ID}/{uid(r)}") (sheetname "{SHEET_NAME}") (sheetfile "03_rails.kicad_sch")'
        title='Renegade_B1:'+NAME
    else:
        r='REF**'
        suffix=path=''
        title=NAME
    lines=[f'(footprint "{title}" '+(''if placement else '(version 20241229) (generator "renegade_land")')+
           f' (layer "F.Cu") {suffix} (descr "Yageo {PART}. Check the 15.24 mm pitch against the taped part.")']
    def tag(name):
        return f'(uuid "{uid(r+"/"+name)}")'if placement else ''
    fields=[('Reference',r,3.14,'F.SilkS'),('Value','1M'if placement else NAME,-3.14,'F.Fab')]
    if placement:fields.extend((k,v,0,'F.Fab')for k,v in [('Datasheet',''),('MPN',PART),('Review',REVIEW)])
    for i,(name,value,y,layer) in enumerate(fields):
        lines.append(f'(property "{name}" "{value}" (at 7.62 {y} 0) (layer "{layer}") '+('(hide yes) ' if i>1 else '')+
            tag(name)+' (effects (font (size 1 1) (thickness 0.15))))')
    lines.extend([path,'(attr through_hole)'])
    for face,x,h,w in [('F.Fab',2.87,1.8,.1),('F.CrtYd',-1.3,2.28,.05)]:
        lines.append(f'(fp_rect (start {x} {-h}) (end {15.24-x:g} {h}) (stroke (width {w}) (type default)) '+
          f'(fill none) (layer "{face}") {tag(face)})')
    for i in range(2):
        net=f'(net "{NETS[placed+i]}") (pintype "passive")' if placement else ''
        lines.append(f'(pad "{i+1}" thru_hole circle (at {15.24*i} 0 {180 if placement else 0}) '+
            f'(size {2*RAD} {2*RAD}) (drill 1) (layers "*.Cu" "*.Mask") {net} {tag("pad"+str(i))})')
    return '\n'.join(lines+[')'])+'\n'


def symbol(text):
    base,=[l for l in text.splitlines() if l.startswith('(symbol "')and 'symbol "R_e391d82f_1_1"' in l]
    new=base.replace('R_e391d82f',KEY).replace('R_* Renegade_B1:PAC5_P40','Renegade_B1:'+NAME)
    assert NAME in new and 'PAC5'not in new
    return p.one(text,base,base+'\n'+new)


def schematic(text):
    text=symbol(text)
    exemplar,=[l for l in text.splitlines()if l.startswith('(symbol (lib_id "B1_power:R_e39')and '"R17"' in l]
    add=[]
    def append(item):add.append(item+f' (uuid {uid("wire"+str(len(add)))}))')
    def wire(a,b):
        append(f'(wire (pts (xy {a[0]:g} {a[1]:g}) (xy {b[0]:g} {b[1]:g})) (stroke (width 0) (type default))')
    y=146.05
    xs=(135.89,156.21,176.53)
    for i,x in enumerate(xs):
        r=REFS[i]
        line=exemplar.replace('R_e391d82f',KEY).replace('R17',r).replace('PAC5_P40',NAME)
        line=line.replace('10k 5W','1M').replace('PAC500001002FAC000',PART)
        line=line.replace('Candidate only. Check grade, fit, temperature and availability.',REVIEW)
        line=line.replace('157.48',str(x)).replace('124.46',str(y)).replace('116.84','138.43').replace('119.38','140.97')
        for j,key in enumerate(re.findall(r'\(uuid ([a-f0-9-]{36})\)',line)):
            line=p.one(line,key,uid(r+(''if not j else '/pin'+str(j))))
        assert uid(r) in line and line.count('(pin "')==2
        add.append(line)
    for i,(a,b) in enumerate(zip(xs,xs[1:])):
        x=(a+b)/2
        wire((a+3.81,y),(x,y))
        wire((x,y),(b-3.81,y))
        append(f'(label "{LOCALS[i]}" (at {x:g} {y} 270) (effects (font (size 1 1)) (justify left bottom))')
    for anchor,end in [(124.46,132.08),(189.23,180.34)]:
        if anchor==124.46:
            text=p.one(text,'(wire (pts (xy 124.46 124.46) (xy 124.46 153.67))','(wire (pts (xy 124.46 124.46) (xy 124.46 146.05))')
            wire((anchor,y),(anchor,153.67))
            append('(junction (at 124.46 146.05) (diameter 0) (color 0 0 0 0)')
        else:wire((anchor,124.46),(anchor,y))
        wire((anchor,y),(end,y))
    text=p.one(text,'(wire (pts (xy 179.07 124.46) (xy 204.47 124.46))','(wire (pts (xy 179.07 124.46) (xy 189.23 124.46))')
    wire((189.23,124.46),(204.47,124.46))
    append('(junction (at 189.23 124.46) (diameter 0) (color 0 0 0 0)')
    append('(text "Backup only. C12 can retain charge." (exclude_from_sim no) (at 156.21 162.56 0) (effects (font (size 1.2 1.2)))')
    return text.rstrip()[:-1]+'\n'+'\n'.join(add)+'\n)\n'


def add_rules(root):
    path=root/PATHS[3]
    rules=path.read_text()
    for side in 'AB':
        test=f"{side}.NetName == 'B_EARLY'"
        assert test in rules
        additions=''.join(f" || {side}.NetName == '{key}'" for key in MID)
        rules=rules.replace(test,test+additions)
    path.write_text(rules)
    path=root/PATHS[4]
    project=p.read(path)
    patterns=project['net_settings']['netclass_patterns']
    pos,=[i for i,row in enumerate(patterns)if row['pattern']=='B_EARLY' and row['netclass']=='plates']
    patterns[pos+1:pos+1]=[dict(netclass='plates',pattern=k)for k in MID]
    path.write_text(json.dumps(project,indent=2,ensure_ascii=False)+'\n')
