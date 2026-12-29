"""P1 layer proposal and connector copper. Keep actual manufacturing definitions on hold."""
from design import *
import shutil
def stack():
    text=MAIN.read_text()
    for i,j in [(4,6),(3,5)]:text=text.replace('In'+str(i)+'.Cu','In'+str(j)+'.Cu')
    for i,j in [(5,7),(4,6)]:text=text.replace('dielectric '+str(i)+'"','dielectric '+str(j)+'"')
    text=text.replace('Ground 4','Ground 6')
    old='(8 "In5.Cu" signal)\n\t\t(10 "In6.Cu" signal)'
    assert old in text
    layers='\n\t\t'.join(f'({2+2*j} "In{j}.Cu" signal)'for j in range(3,7))
    text=text.replace(old,layers)
    start=text.index('(layer "dielectric 3"')
    end=text.index('(layer "In5.Cu"',start)
    orig=text[start:end]
    assert '(thickness 0.47)'in orig
    middle=''
    for j,value in [(3,.14),(4,.12),(5,.14)]:
        middle+=orig.replace('dielectric 3','dielectric '+str(j)).replace('0.47',str(value)).replace('prepreg','core'if j==4 else 'prepreg')
        if j!=5:middle+=f'(layer "In{j}.Cu"\n\t\t\t\t(type "copper")\n\t\t\t\t(thickness 0.035)\n\t\t\t)\n\t\t\t'
    text=text[:start]+middle+text[end:]
    text=text.replace('(rev "B1-T")','(rev "P1 trial")').replace('Renegade  /  Main"','Renegade  /  Main with panel edge"')
    FILE.write_text(retire(text))
    settings=json.loads(MAIN.with_suffix('.kicad_pro').read_text())
    settings['meta']['filename']='Main_P1.kicad_pro'
    assert not settings['board']['design_settings']['drc_exclusions']
    FILE.with_suffix('.kicad_pro').write_text(json.dumps(settings,indent=2,ensure_ascii=False)+'\n')
    shutil.copyfile(MAIN.with_suffix('.kicad_dru'),FILE.with_suffix('.kicad_dru'))
def pattern():
    raw=f'''(footprint "{PART}" (version 20241229) (generator "pcbnew")
      (layer "F.Cu")(descr "Mates with J901 only. Unreleased selective contact trial.")
      (property "Reference" "REF**" (at 0 13)(layer "F.SilkS")(effects(font(size 1 1)(thickness .16))))
      (property "Value" "{PART}" (at 0 16)(layer "F.Fab")(hide yes)(effects(font(size 1 1)(thickness .16))))
      (attr smd exclude_from_bom exclude_from_pos_files)
    '''
    for pin,c in contacts().items():
        side=c['layer'][0]
        x,y=c['center']
        w,h=c['size']
        raw+=f'  (pad "{pin}" connect rect (at {x-AXIS:.5f} {y-Y:.5f})(size {w} {h})(layers "{side}.Cu" "{side}.Mask"))\n'
    for side in ('F','B'):
        raw+=f'  (fp_rect(start -15.7 0.35)(end 15.7 9.8)(stroke(width .05)(type solid))(fill no)(layer "{side}.CrtYd"))\n'
    (LIB/(PART+'.kicad_mod')).write_text(raw+')\n')
def retire(text):
    """Remove complete top-level objects only. Preserve the input board and KiCad-owned child objects."""
    chunks=text.split('\n\t(')
    kept=[chunks[0]]
    retired=[];edges=0;cuts=0
    for group in chunks[1:]:
        if group.startswith('footprint '):
            name=re.search(r'\(property "Reference" "([^"]+)"',group).group(1)
            if name in DISPLACED:
                retired.append(name);continue
        if group.startswith('net ') and any('unconnected-('+n+'-' in group for n in DISPLACED):continue
        # Two wipers are local to the panel. Remove their complete Main networks.
        if any('(net "'+name+'")' in '('+group for name in LOCAL_NETS) and group.startswith(('net ','segment','via','zone')):
            continue
        # Trim the two abandoned branches at their existing common points.
        if group.startswith('segment') and '(layer "F.Cu")'in group:
            if '(net "DR_BASS_BOTTOM")'in group:
                cuts+=1;continue
            if '(net "CL_BASS_TOP")'in group:
                coords=[float(x)for x in re.findall(r'\((?:start|end) ([-\d.]+) ',group)]
                if min(coords)<40.05:cuts+=1;continue
        if group.startswith('gr_line')and '(layer "Edge.Cuts")'in group and '(start 0 0)'in group and '(end 398 0)'in group:
            edges+=1;continue
        if group.startswith('gr_text '):
            string=group.split('"')[1]
            if string in ['RV'+str(j) for j in range(1,10)]:continue
            if string=='1':
                x,y=map(float,re.search(r'\(at ([-\d.]+) ([-\d.]+)',group).groups())
                if y<16 and x!=289.:continue
            group=group.replace('RENEGADE   /   MAIN   /   B1','RENEGADE   /   MAIN   /   P1')
        kept.append(group)
    assert cuts==9,cuts
    assert sorted(retired)==DISPLACED and edges==1,(retired,edges)
    return '\n\t('.join(kept)
