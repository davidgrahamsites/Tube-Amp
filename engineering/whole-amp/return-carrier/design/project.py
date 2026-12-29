"""Native editor defaults and class assignments. Apply only to the isolated low-voltage prototype."""
from parts import ROOT,NAME
import json


def create(folder):
    shared=ROOT.parent/'revision-b-layout/cad/reverb/Reverb_B.kicad_pro'
    template=json.loads(shared.read_bytes())
    before=template['board']['design_settings']
    assert not before['drc_exclusions']and not any(v=='ignore'for v in before['rule_severities'].values())
    cfg=dict(meta={'version':2},defaults=before['defaults'],drc_exclusions=[],
        rule_severities=before['rule_severities'],track_widths=[0,.2,.25,.3,.4,.5,.6,.8,1.0,1.2],
        via_dimensions=[dict(diameter=a,drill=b)for a,b in [(0,0),(.6,.3),(.7,.35),(.8,.4)]])
    cfg['rules']=dict(before['rules'],min_clearance=.2,min_track_width=.2,min_connection=.18,
        min_copper_edge_clearance=1.,min_hole_clearance=.245,min_hole_to_hole=.25,
        min_silk_clearance=.1,min_through_hole_diameter=.2,min_via_diameter=.6,
        min_via_annular_width=.15,min_text_height=.8,min_text_thickness=.11)
    n=template['net_settings']['classes'][0]
    classes=[dict(n,name=c,priority=i-1,clearance=.2,track_width=w,via_diameter=.6,via_drill=.3)
             for i,(c,w)in enumerate([('Default',.25),('Bypass',.45),('Bridge',.8),('Power',1.0)])]
    groups={'Power':['BENCH_15V','GND'],'Bridge':['*/OUTPL','*/OUTNL','*/LO_P','*/LO_N'],
            'Bypass':['*/BSPR','*/BSNR','*/BSPL','*/BSNL','*/GVDD']}
    patterns=[dict(netclass=cl,pattern=k)for cl,pats in groups.items()for k in pats]
    nets=dict(classes=classes,meta={'version':5},netclass_patterns=patterns,net_colors=None,netclass_assignments=None)
    file=folder/(NAME+'.kicad_pro')
    doc=dict(meta=dict(filename=file.name,version=1),board=dict(design_settings=cfg),net_settings=nets)
    doc['erc']=dict(meta=dict(version=0),erc_exclusions=[],rule_severities={
        key:'warning' for key in ('single_global_label','four_way_junction','simulation_model_issue','footprint_filter')})
    file.write_text(json.dumps(doc,indent=2)+'\n')
