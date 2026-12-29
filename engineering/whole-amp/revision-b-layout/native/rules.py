"""Write KiCad rule groups from the dated insulation pairs. Never exclude violations."""
from itertools import combinations_with_replacement
from collections import defaultdict
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'constraints'))
from domain import entry,gap,distance,read
from paths import pcb,OLD,dump

def trigger(keys,letter):
    return '('+' || '.join(f"{letter}.NetName == '{key}'" for key in sorted(keys))+')'


def make_rule(label,kind,mm,test=None):
    condition='(condition "'+test+'") ' if test else ''
    return f'(rule "{label}" {condition}(constraint {kind} (min {mm:g}mm)))'


def surface(test):
    # Both features must actually touch a common exterior face.
    # The independent air-gap rule also applies to embedded copper.
    join=" || ".join(f"(A.existsOnLayer('{side}.Cu') && B.existsOnLayer('{side}.Cu'))" for side in ('F','B'))
    return '('+test+') && ('+join+')'


def pair_rules(levels):
    """Resolve each surface pair explicitly when either broad rule could give a different floor."""
    for left,right in combinations_with_replacement(sorted(levels),2):
        value=distance(left,right)
        general={distance(key,'process')for key in (left,right)if gap(key,'process')>1}
        if not general:
            assert value==gap(left,right)
            continue
        # KiCad takes the last applicable custom rule. A larger minimum is not automatic.
        if general=={value}:continue
        a,b=levels[left],levels[right]
        cond=trigger(a,'A')+' && '+trigger(b,'B')
        if left!=right:
            cond='('+cond+') || ('+trigger(a,'B')+' && '+trigger(b,'A')+')'
        yield make_rule(left+' to '+right+' surface','creepage',value,surface(cond))


def generate(tag,folder):
    board=pcb(tag).stem
    data=entry(tag)
    source=read(OLD/'boards/Renegade_PowerControl.kicad_pro')
    params=source['board']['design_settings']
    assert not params['drc_exclusions']
    params['rules'].update(min_clearance=.25,min_track_width=.30,min_copper_edge_clearance=1.,
        min_groove_width=1.,min_silk_clearance=.1,min_via_annular_width=.15,min_via_diameter=.7)
    params['track_widths']=[0.,.30,.4,.5,.6,.8,1.,1.2,1.6,2.,2.8,3.6,4.6,6.2]
    params['via_dimensions']=[{'diameter':q,'drill':d} for q,d in [(0,0),(.75,.35),(.95,.45),(1.2,.6)]]
    base=source['net_settings']['classes'][0]
    base.update(via_diameter=.75,via_drill=.35)
    classes=[base]
    levels=defaultdict(list)
    patterns=[]
    for name,net in data.items():
        levels[net['level']].append(name)
        patterns.append(dict(netclass=net['level'],pattern=name))
    for cls,names in levels.items():
        example=data[names[0]]
        classes.append(dict(base,name=cls,clearance=example['air'],track_width=max(.4,max(data[n]['floor'] for n in names))))
    pro=dict(meta=dict(filename=board+'.kicad_pro',version=1),board=dict(design_settings=params),
       net_settings=dict(classes=classes,meta={'version':5},net_colors=None,netclass_assignments=None,netclass_patterns=patterns))
    dump(folder/(board+'.kicad_pro'),pro)
    rules=['(version 1)',make_rule('Minimum track','track_width',.30),make_rule('Board perimeter','edge_clearance',1)]
    for w in sorted({r['floor'] for r in data.values()}-{.30}):
        rules.append(make_rule(f'Conductor minimum {w} mm','track_width',w,trigger([key for key,r in data.items() if r['floor']==w],'A')))
    # Group predicates also include the unassigned pin on the opposite side.
    for cls,names in sorted(levels.items(),key=lambda t:gap(t[0],'process')):
        a=gap(cls,'process')
        at=trigger(names,'A')
        cond=at+' || '+trigger(names,'B')
        if a>.25:
            rules.append(make_rule(cls+' through air','clearance',a,cond))
        if a>1:
            # A complete object inside this offset cannot reach the exterior edge.
            # Retain 1 mm edge clearance to internal unplated grooves.
            rules.append(make_rule(cls+' board edge','edge_clearance',a,at+f" && !A.enclosedByArea('Inset{int(10*a)}')"))
            rules.append(make_rule(cls+' along surface','creepage',distance(cls,'process'),surface(cond)))
    rules.extend(pair_rules(levels))
    (folder/(board+'.kicad_dru')).write_text('\n'.join(rules)+'\n')
