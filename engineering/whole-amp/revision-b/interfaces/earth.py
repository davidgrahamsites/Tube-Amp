"""Check the 600R-1 baseline and inject assembly errors into the separate revision B bond schedule."""
from hashlib import sha256
import json
from pathlib import Path
import sys

REV=Path(__file__).resolve().parents[1]
W=REV.parent
sys.path.insert(0,str(W/'design-review'/'tools'))
from interfaces import verify_bond

# A protected set is an assembly check point. Confirm the installed surface and mounting hardware.
METAL={
    'chassis':'Bare protective chassis contact at JPE1. Dedicated fastener.',
    'front':'Faceplate, decorative trim and metal control bodies.',
    'back':'Rear panel and mains inlet mounting plate.',
    'top':'Removable perforated cover and guard. Check every separate section.',
    'bottom':'Underside shield or bottom service cover.',
    'power frame':'Power transformer frame, exposed core clamps and end bells.',
    'output frame':'Output transformer frame and end bells.',
    'choke frame':'Choke clamp and metal cover.',
    'auxiliary':'Exposed magnetic frames, including the return transformer.',
    'heat sink':'Accessible heat spreaders. Isolate every live tab from metal.',
    'hardware':'Accessible rails, handles, ferrules, fasteners and brackets near electrical parts.',
    'cabinet':'Speaker basket and grille. Keep both speaker terminals clear of the frame.'
}
INSULATED={
    'J1':'Input sleeve and normal. Use an insulated bushing.',
    'J2':'Channel and reverb footswitch sleeve. Isolate the sleeve from the panel.',
    'J3':'Send screen to JM902.2 only at the panel.',
    'J4':'Return screen to JM902.4. Check the normal contact with and without a plug.',
    'J5':'Speaker common. Keep the selector, basket and mounting nut out of the current path.',
    'expression':'Dedicated position reference, jack sleeve and switched detection hardware.',
    'tank drive':'JR2.2 to the driver bypass return. No common tank input screen path.',
    'tank pickup':'JR3.2 to R606.2 and R607.2. Check the case connection before mounting.',
    'pots':'Insulate signal lugs, pot returns and cable shields from the cases.',
    'spacers':'Isolate screw heads, spacers and shields from circuit common.',
    'bridge':'Keep both driven legs off chassis and circuit common. Check connector shells.',
    'service':'Check any fitted debug shield, USB shell or probe lead for a second path.'
}
# The two bridge conductors are separately floating. They are not signal returns.
FLOATING=['bridge positive','bridge negative']


def reachable(source,edges):
    seen={source}
    old=0
    while old!=len(seen):
        old=len(seen)
        for a,b in edges:
            if a in seen or b in seen:
                seen.update((a,b))
    return seen


def inspect(edges):
    protective=reachable('J7.3',[(a,b) for a,b in edges if (a,b)!=('GND','chassis')])
    isolated=reachable('GND',[(a,b) for a,b in edges if (a,b)!=('GND','chassis')])
    together=reachable('J7.3',edges)
    return dict(direct=edges.count(('J7.3','JPE1'))==1 and edges.count(('JPE1','chassis'))==1,
                separate_bond=edges.count(('GND','chassis'))==1 and 'GND' in together,
                protected=set(METAL).issubset(protective) and 'JPE2' in protective,
                no_parallel_path=not isolated.intersection(protective) and 'chassis' not in isolated,
                isolated_bridge=not (set(FLOATING)&(together|isolated)) and FLOATING[1] not in reachable(FLOATING[0],edges))


def main():
    historic=verify_bond()
    frozen=json.loads((W/'design-review/evidence/interfaces.json').read_text())['logical_bond']
    assert historic==frozen
    assert historic['PE']==[['J7','3'],['JPE1','1'],['JPE2','1']]
    harness=json.loads((W/'three-board-layout/panel-jack-harness.json').read_text())
    assert harness['grounding']['signal_bond']=='GB1' and harness['grounding']['safety_stud']=='JPE1'
    pe=[('J7.3','JPE1'),('JPE1','chassis'),('chassis','JPE2')]
    pe+=[('JPE2',part) for part in METAL if part!='chassis']
    audio=[('GND',key) for key in INSULATED if key!='bridge']
    gb=('GND','chassis')
    edges=pe+audio+[gb]
    control=inspect(edges)
    assert all(control.values())
    cases=[]
    def test(label,trial,key):
        result=inspect(trial)
        assert not result[key], (label,result)
        cases.append(dict(injection=label,detected_by=[k for k,v in result.items() if not v]))
    for joint in pe:
        test('Open protective path '+' to '.join(joint),[x for x in edges if x!=joint],'protected')
    test('Open GB1',edges[:-1],'separate_bond')
    test('Duplicate GB1',edges+[gb],'separate_bond')
    for _,contact in audio:
        test('Short to panel '+contact,edges+[(contact,'front')],'no_parallel_path')
    for contact in FLOATING:
        for fault in ('GND','chassis'):
            test('Short '+contact+' to '+fault,edges+[(contact,fault)],'isolated_bridge')
    test('Bridge legs shorted',edges+[tuple(FLOATING)],'isolated_bridge')
    for bad in ('inlet switch','fuse','signal connector','PCB'):
        test('Insert '+bad+' in PE',edges[1:]+[('J7.3',bad),(bad,'JPE1')],'direct')
    data=dict(hardware_verified=False,source=historic,nominal=control,protection=METAL,
              isolate=INSULATED,edges=edges,faults=cases,source_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
              scope='Model protective bonding independently of the audio circuit. JPE2 names a group of qualified paths. It is not a daisy chain or a mounting instruction. GB1 is permanent. Remove the edge in the graph only.',
              limits='The auxiliary assembly edges are a proposed schedule. Confirm whether each metal part exists, is exposed or double insulated, and whether the connection is needed. Establish actual currents, fault clearing, conductor cross section, terminal system and insulation before release. No physical continuity, touch-current or dielectric test.')
    (REV/'evidence/earth.json').write_text(json.dumps(data,indent=2)+'\n')
    print(len(historic['checks']),len(METAL),len(INSULATED),len(cases))


if __name__=='__main__':
    main()
