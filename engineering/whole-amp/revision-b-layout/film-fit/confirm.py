"""Recompute the two copper inputs, native inventory and critical dimensional results."""
import json
from copy import deepcopy
from math import isclose,sqrt
from pathlib import Path
import sys,os
from subprocess import run
from tempfile import TemporaryDirectory
from trial import V,E,L,BOARD,sha,read,inputs,build,LOCK
from place import LIMITED,placements
from receipts import INITIAL

ROOT=L/'film-review'

def equal(a,b):
    assert isclose(a,b,abs_tol=5.1e-7),(a,b)

def geometry(d):
    assert d['parent']==LOCK and not any(d[k]for k in ('hardware_verified','release','operation_authorized'))
    for src,digest in d['references'].items():
        assert sha(L.parents[2]/src)==digest
    assert d['maximum_dimensions']==[58,26,41]
    for key,shift in (('0',0),('0.25',.25),('0.5',.5)):
        case=d['center_displacement'][key]
        equal(case['minimum'],55.46-29-14.65-1.30-2*shift)
        assert bool(case['failed_pairs'])==(shift==.5)
    assert len(d['center_displacement']['0.5']['failed_pairs'])==10
    pairs=d['center_displacement']['0']['closest']
    for a,b,limit in [('C12','C25',123.995-55.46-58),('C12','C13',49.92-13.40-26),
                      ('C25','J1106',167.78-4.20-123.995-29),('C26','JP025',77.65-4.2-49.92-13)]:
        equal(min(v for v,name,kind in pairs[a] if name==b),limit)
    equal(d['lead_fit']['corner_radius'],sqrt(.5))
    equal(d['lead_fit']['minimum_zero_slack_hole'],1.40+sqrt(2))
    equal(d['above_required'],47.20-41-5.5)
    equal(d['plug_to_fixed_header'][0],93.78-3.81-77.65-11.8)
    equal(d['plug_pairs'][0][0],147.10-4.2-130.5-11.8)
    equal(d['access']['assumed_engagement_before_removal'],11.25-7.67+.50)
    equal(d['access']['free_after_removal'],186.75-11.25-167.78-5.30)
    equal(d['isolation']['min_web'],51.190-48.305-1.30)
    equal(d['isolation']['min_air'],7.35-1.60)
    equal(d['isolation']['min_surface_extra'],2*sqrt(3.425**2+3.025**2)+1.30-1.60-8)
    assert d['isolation']['min_trace']>=1.0 and d['isolation']['min_pad']>=1.0
    assert d['isolation']['pairs']==62 and d['isolation']['zone_reliefs']==34
    assert len(d['interfaces'])==26 and sum(map(len,d['connector_slots'].values()))==20
    equal(d['tray']['supports']['H4']['nearest_hv_land'][0],sqrt(9.83**2+5.25**2)-1.05-3.45)
    equal(d['isolation']['backup_to_heater'][0],sqrt((18.11-14.65)**2+(94.45-61.14)**2)-.90-.80)
    assert d['tray']['supports']['H6']['nearest_pad'][0]>0
    assert d['tray']['shared_depth_shortfall']==105.2
    equal(d['tray']['dimensions']['C12']['tray_wall'],13.40-13+3.25-2)
    assert d['tray']['origin']==[30.50,3.25,12.6]

def prefill():
    record=read(E/('limited.json' if LIMITED else 'project.json'))
    with TemporaryDirectory(prefix='.film-fit-',dir=L)as t:
        board=build(Path(t))
        assert sha(board)==record['unfilled'],sha(board)
    print('confirm.py input',record['unfilled'][:12],flush=True)

def verify():
    rec=read(E/'project.json')
    identity=read(E/'identity.json')
    fit=read(E/'assembly.json')
    old=read(E/'limited.json')
    assert rec['inputs']==inputs()
    assert rec['candidate'][str(BOARD)]==identity['candidate']==fit['candidate']==sha(ROOT/BOARD)!=INITIAL
    assert old['candidate']==INITIAL and old['web']<1.30
    assert rec['parent']==identity['parent']==fit['parent']==old['parent']==LOCK
    assert all(sha(ROOT/k)==v for k,v in rec['candidate'].items()) and len(rec['candidate'])==59
    assert all(sha(L/k)==v for k,v in rec['factory'].items())
    assert not any(rec['readback']['checks']['pcb'][k]for k in ('exit','ignored_checks','schematic_parity','unconnected_items','violations'))
    assert rec['readback']['checks']['sch']['violations']==rec['readback']['checks']['sch']['exit']==0
    assert all(not a[k] for a in [fit,rec,identity,old] for k in ('release','hardware_verified','operation_authorized'))
    assert identity['physical_lands']==546 and identity['unique_pins']==525
    assert identity['unchanged_protected_traces']['BRK_OUT']==9
    assert (identity['moved_lands'],identity['moved_openings'],identity['moved_footprints'])==(132,19,56)
    assert all(m['to']==list(placements()[r])for r,m in identity['moves'].items())
    assert len({k for row in identity['moves'].values()for k in row['land_ids']})==151
    geometry(fit)
    for k,new in [('release',True),('maximum_dimensions',[57,25,40]),('plug_to_fixed_header',[0.31]),
                  ('plug_pairs',[[0.4]]),('above_required',0.0)]:
        try:geometry({**fit,k:new})
        except AssertionError:pass
        else:raise AssertionError(k)
    assert rec['candidate'][str(BOARD)][:12] in (V/'index.html').read_text()
    print('confirm.py verified',rec['candidate'][str(BOARD)],'and rejected five bad records')

if __name__=='__main__':
    assert __debug__
    prefill()
    if not LIMITED:
        verify()
        run([sys.executable,'-B',Path(__file__).resolve()],check=True,
            env={**os.environ,'RENEGADE_FILM_VARIANT':'limited'})

