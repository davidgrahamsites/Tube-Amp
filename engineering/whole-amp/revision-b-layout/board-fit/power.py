"""Read-only Power check of the shifted plug bodies, slot dimensions and one withdrawal path."""
from collections import Counter,defaultdict
from itertools import combinations
from math import hypot
from shapely.geometry import Point,LineString,box
from shapely.affinity import translate
import json,sys
import lid,native as n
from study import tidy

PAN=n.C/'power-film/panasonic-contract.json'
SCOPE=n.D/'power-inputs.json'
SWEEP=n.L/'mating/evidence/sweep.json'
PACK=n.W/'revision-b/evidence/power-packages.json'
BOARD=next((n.P/'power').glob('*.kicad_pcb'))


def bounds(plug,part):
    x,y,u,v=plug.bounds
    a,b,c,d=part.bounds
    return [min(u,c)-max(x,a),min(v,d)-max(y,b)]


def slot_study(board,parts):
    out=defaultdict(list)
    for p in board.pads():
        if p.kind!='np_thru_hole'or p.shape!='oval' or not p.ref.startswith('J'):continue
        x,y,u,v=p.geom.bounds
        w=min(u-x,v-y);length=max(u-x,v-y)
        rad=w/2;d=(length-w)/2
        assert abs(w-1.3)<1.e-6
        a,b=(0,d)if v-y>u-x else(d,0)
        line=LineString([(p.x-a,p.y-b),(p.x+a,p.y+b)])
        metal=[q for q in board.pads() if q.ref==p.ref and q.kind=='thru_hole']
        near=min(line.distance(box(*q.geom.bounds))-rad for q in metal)
        # Restrict the slot to its central rectangle. Use containing pad rectangles.
        # Every surface path linking opposite rows crosses the nearest slot end or a longer route.
        high=p.ref=='J1109'
        pitch,pad,extent=(10.16,3.5,7.5+1.75)if high else(7.62,2.1,1.8)
        assert abs(near-(pitch/2-pad/2-rad))<1.e-6
        minimum=2*hypot(near,d-extent)+w
        fixed=min((line.distance(box(*v['body']))-rad,k)for k,v in parts.items()
                    if k!=p.ref and v['body'])
        out[p.ref].append(dict(xy=[p.x,p.y],length=length,width=w,shape_bounds=p.geom.bounds,
               gap_to_own_land=near,pad_air=pitch-pad,ideal_surface_lower=minimum,nonowner_body=fixed))
    return dict(sorted(out.items()))


def sqp(board,parts,pk):
    active={r['ref']:r for r in n.read(PACK)['parts']}
    rows={}
    for ref in ('R803','R804'):
        assert active[ref]['mpn']==pk['mpn']
        a,b=[q for q in board.pads()if q.ref==ref]
        x=(a.x+b.x)/2;y=(a.y+b.y)/2
        pitch=abs(a.x-b.x)
        length=pk['length'][2]
        assert abs(a.y-b.y)<1.e-5
        width=pk['width_max']
        body=box(x-length/2,y-width/2,x+length/2,y+width/2)
        rows[ref]=dict(pitch=pitch,holes=[[q.x,q.y,q.drill]for q in (a,b)],max_box=body.bounds,
             drawing=parts[ref]['body'],free_each=[(pitch-u)/2 for u in pk['length']],
             max_body_crossings={k:bounds(body,box(*v['body'])) for k,v in parts.items()if
                  v['body']and k!=ref and box(*v['body']).intersection(body).area>1.e-6},
             illustrative_pitch_3_each=length+6,lead_slack=min(a.drill,b.drill)-pk['lead_max'])
    return rows


def terminal_envelopes(parts,pins,pk):
    m=n.read(SCOPE)
    y=n.read(lid.HARNESS)['interfaces']
    plugs={};summary={}
    for ref,p in sorted(pins.items()):
        part=parts[ref]
        link=y.get(ref,y.get(part['value']))
        family=link['type']if link else 'VH2'
        if not link:assert ref=='J1112' and part['value']=='R234'
        row=dict(family=family,value=part['value'],assigned=link['assigned_in_study']if link else None)
        summary[ref]=row
        if family.startswith('G'):
            axis,plug=lid.physical(p,part)
        elif family=='C5':
            assert ref=='JC021' and part['value']==m['jc021']['header']
            x0,y0=p['1'];x1,y1=p['5']
            assert abs(y0-y1)<1.e-5 and abs(x0-x1-4*5.08)<1.e-5
            assert abs(part['body'][3]-y0-4.8)<1.e-5
            axis=[0,1]
            plug=box(x1-2.54,y0-3.7,x0+2.54,y0+11.3)
        else:
            row.update(height={'X2':9.8,'X3':9.8,'PH2':8.,'VH2':16.5,'HV2':28.95}[family],
                bottom_offset_unknown=(family=='HV2'))
            continue
        assert len(p)==int(family[1])
        plugs[ref]=plug
        row.update(axis=axis,box=plug.bounds,trial_height=21.9)
        for q in ('1',str(len(p))):assert q in p
        row['pins']=[p['1'],p[str(len(p))]]
    return summary,plugs


def checks(m,plugs,parts,pk,film):
    def height(k):
        if k=='C26':return film['body_nominal_L_W_H_mm'][2]+film['body_tolerance_plus_minus_mm'][2]
        if k=='C27':return pk['other']['C27'][1]
        if k in ('D201','D202'):return pk['st']['height']
        if k=='D6':return 9.65
        if k.startswith('J'):return 12.
        if k=='R803':return pk['sq']['height_max']
        if k.startswith('D'):return pk['other']['diode'][0]
        if k.startswith('R'):return pk['other']['resistor'][0]
        return None
    def ruler(k,shape):
        tab=parts[k]
        if not tab['body']:return None
        bb=box(*tab['body'])
        return dict(overlap_xy=bounds(shape,bb),height=height(k),margin=12-height(k) if height(k)!=None else None)
    for ref,v in plugs.items():
        row=m[ref]
        row['body_checks']={k:ruler(k,v) for k,t in sorted(parts.items())if k!=ref and t['body']
             and box(*t['yard']).intersection(v).area>1.e-5}
        row['reversed_encounters']={}
        for direction in (-1,1):
            u,w=row['axis']
            shifted=translate(v,direction*.5*u,direction*.5*w)
            row[f'split_{direction:+}']=dict(nearest_plug=min((shifted.distance(p),k)for k,p in plugs.items()if ref!=k),
                    body_overlaps={k:bounds(shifted,box(*t['body']))for k,t in parts.items()if k!=ref and t['body']
                     and shifted.intersection(box(*t['body'])).area>1.e-6})
        flip=translate(v,-7.60*u,-7.60*w)
        row['reversed_encounters']=dict(box=flip.bounds,
              nearest_plug=min((flip.distance(p),k)for k,p in plugs.items()if k!=ref),
              body_overlap=[k for k,t in sorted(parts.items())if t['body']and ref!=k and
                        flip.intersection(box(*t['body'])).area>1.e-6])
    return sorted((a.distance(b),i,j)for (i,a),(j,b)in combinations(plugs.items(),2))


def withdrawal(plugs,parts):
    old=n.read(SWEEP)['trial']
    assert old['wire_example']['span']==11.25
    x,y,u,v=old['left_full']['box']
    face=parts['J1109']['body'][0]
    assert abs(u-face)<1.e-5 and abs((u-x)-50.5)<1.e-5
    box0=box(x,y,u,v)
    wire=box(x-11.25,y,x,v)
    nearest=sorted((wire.distance(box(*t['yard'])),k)for k,t in parts.items()if t['yard'])
    pinbody=plugs['J1106']
    room=box0.distance(pinbody)
    room_alt=box0.distance(box(*parts['J1106']['yard']))
    can=n.read(lid.BASE)['vents']['axes']['C29']
    return dict(opening_at_x=u,body_xy=box0.bounds,full_wire_xy=wire.bounds,
        centered_old_gap=old['sweep_to_G'][0][0],new_gap=room,free_before_J1106_removal=room-11.25,
        assumed_engagement_before_removal=11.25-room+.5,free_after_removal=room_alt-11.25,
        nearest_to_wire=nearest[:4],nearest_plug_after=min((wire.distance(p),k)for k,p in plugs.items()if k!='J1106'),
        c29_square_gap=pinbody.distance(box(*parts['C29']['body'])),
        c29_max_cylinder_gap=pinbody.distance(Point(*can['power']))-11.5,
        C29_to_swept_wire=wire.distance(Point(*can['power']))-11.5,
        old_J1109_upper=old['two_bends']['top'],height_reserve=old['two_bends']['edge_below_main'])


def build():
    signed=n.read(n.NATIVE)
    assert not signed['release']and n.sha(BOARD)==signed['boards']['power']['board_hash']
    raw=n.load_board(BOARD)
    assert not raw.arcs and not raw.warnings
    parts=n.footprints(BOARD.read_text())
    pins=defaultdict(dict)
    for p in raw.pads():
        if p.ref.startswith('J')and p.kind=='thru_hole':
            pins[p.ref][p.number]=(p.x,p.y)
    pk=n.read(SCOPE)
    film=n.read(PAN)
    body=sqp(raw,parts,pk['sq'])
    m,plugs=terminal_envelopes(parts,pins,pk)
    ranking=checks(m,plugs,parts,pk,film)
    x,y=plugs['J1104'],plugs['JP027']
    cen=plugs['JP026']
    diag=sorted((translate(x,i*.5,0).distance(translate(y,j*.5,0)),i,j)for i in (-1,1)for j in(-1,1))
    shift=n.read(n.TRIAL)
    limit=shift['main'][2]-shift['thickness']-shift['tail_below_board']-shift['power'][2]
    f=parts['C26']['body']
    foil={}
    for label,cut in [('upper',0),('nominal',.5),('lower',1.)]:
        b=box(f[0]+cut,f[1]+cut,f[2]-cut,f[3]-cut)
        foil[label]=[bounds(translate(plugs['J1105'],0,v),b)for v in (-.5,0,.5)]
    links=[n.NATIVE,n.TRIAL,n.W/'revision-b-layout/capture/interfaces.py',n.PARTS,
       n.C/'candidate-register.csv',lid.HARNESS,lid.BASE,lid.SOCKET,lid.R/'harness/families.py',SWEEP,PACK,PAN,SCOPE,
       n.D/'native.py',n.D/'lid.py',n.D/'power.py']
    return tidy(dict(release=False,operation_authorized=False,hardware_verified=False,units='board mm',hash=n.sha(BOARD),
       files={str(p.relative_to(n.W.parent)):n.sha(p)for p in links},parameters=pk,interfaces=m,
       counts=Counter(row['family']for row in m.values()),nearest_pairs=ranking[:10],slots=slot_study(raw,parts),
       j1109=withdrawal(plugs,parts),diagonal=diag,resistors=body,
       power_to_tails=limit,with_screen=limit-shift['required_vertical_trial'],
       seated_headroom=limit-21.9,entry_headroom=limit-30.2,
       film_overlap=foil,jp026_to_shifted_r803=bounds(cen,box(*body['R803']['max_box']))))


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertion checks.')
    assert sys.argv[1:]in ([],['--write'])
    q=build()
    text=json.dumps(q,indent=1,ensure_ascii=False)+'\n'
    target=n.D/'power.json'
    if sys.argv[1:]:target.write_text(text)
    assert text==target.read_text()
    print('Power',q['counts'],q['nearest_pairs'][:3],n.sha(target)[:16])
