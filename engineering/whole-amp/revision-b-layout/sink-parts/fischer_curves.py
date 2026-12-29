"""Measure two published curve points. Evaluate independent contacts on the saved board."""
from itertools import product
import numpy as np
from baseline import NAMES,TABS


def select(s):
    cfg=s.spec['catalog']
    out={}
    for name in NAMES[:2]:
        p=cfg['profiles'][name]
        assert p['width_height_depth_mm']==s.fit['width_height_depth_mm'][name]
        assert p['width_height_depth_mm'][1]==75 and p['part'].endswith('75 SA')
        y0,y1,y=p['y_low'],p['y_high'],p['y_curve']
        assert y0>y>y1
        reading=p['low_tick_K_W']+(y0-y)/(y0-y1)
        step=cfg['round_to_K_W']
        selected=round(round(reading/step)*step,3)
        penalty={}
        for k in ('primary','lower_coupling'):
            limit=s.targets[k][NAMES.index(name)]
            penalty[k]=dict(deficit_K_W=selected-limit,cut_pct=100*(1-limit/selected))
        out[name]=dict(read_K_W=reading,used_K_W=selected,shortfall=penalty)
    return out


def evaluate(s,pair,all_mounts=False):
    report=dict(pair_K_W=pair)
    for tag,extra in [('nominal',0.),('increased',s.add)]:
        temp,checks=s.board.compare(pair,extra)
        report[tag]=dict(board=s.summarize(temp[:,2:]),all_tabs=s.summarize(s.tabs(pair,extra)),
                         peak_error_K=checks['project_delta_K'])
    if all_mounts:
        tests=[]
        for values in product((0.,s.add),repeat=4):
            t,_,_=s.board.branch(pair,np.array(values))
            tests.append(s.summarize(t[:,2:]))
        report['contact_combinations']=len(tests)
        report['worst_by_tap']={k:max((r[k]for r in tests),key=lambda x:x['peak_C'])for k in ['120','220']}
    return report


def profile_runs(s):
    measured=select(s)
    a,b=[p['used_K_W']for p in measured.values()]
    shift=s.spec['catalog']['reading_shift_K_W']
    options={'restricted':s.targets['restricted'],'primary':s.targets['primary'],
             'vertical':[a,b,.5],'low_coupling':[a,b,.3],'uncoupled':[a,b,0],
             'favorable':[a-shift,b-shift,0.],'adverse':[a+shift,b+shift,.5],
             'horizontal_low':[a*1.15,b*1.15,.5],'horizontal_high':[a*1.20,b*1.20,.5]}
    fits={k:evaluate(s,pair,k in ('vertical','favorable'))for k,pair in options.items()}
    for key in ['restricted','primary']:
        for trial,tag in [('nominal','0.0'),('increased','0.2')]:
            for method in ['board','all_tabs']:
                for tap in ['120','220']:
                    result=fits[key][trial][method][tap]
                    base=s.history['heat'][key][tag][method][tap]
                    assert abs(result['peak_C']-base['peak_C'])<1.e-7 and result['over']==base['over']
    return dict(curves=measured,results=fits)
