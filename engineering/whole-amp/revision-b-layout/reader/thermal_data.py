"""Send calibrated scales, source notes and separate board models to the offline heat reader."""
from pathlib import Path
from base64 import b64encode
import json
import sys
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'heat'))
from positions import E,sha,read,positions,pcb,NAMES
from contributions import circuit_index,IDS,INITIAL

STANDARD=[
 ('target-1-272','220 V · Clean · light auxiliary load'),
 ('target-1-325','220 V · Clean · high auxiliary load'),
 ('target-1-102','132 V · high U4 load'),
 ('target-1-453','242 V · high winding load'),
 ('target-1-272-quiet-64','220 V · quiet · light auxiliary load'),
 ('target-1-272-half-64','220 V · half input level'),
 ('target-1-325-drive-64','220 V · Drive · high auxiliary load'),
 ('target-1-102-joint','132 V · 50 mΩ contacts'),
 ('target-1-102-esr','132 V · high reservoir loss'),
 ('target-1-102-none','132 V · omit contact and C29/C30 series loss'),
 ('all_lands-1-102','132 V · full heat into the board'),
 ('grille-1-102','132 V · more air cooling'),
 ('shielded-1-102','132 V · restricted cooling'),
 ('target_leads-1-272','220 V · separate axial resistor leads'),
 ('target_leads-1-102','132 V · separate axial resistor leads'),
 ('target_mute_junction-1-272','Wet mute · U12 at 16 V peak · 1 kHz'),
 ('target_mute_levels-1-272','Wet mute · peak U12 loss by signal level'),
 ('target_mute_resistor-1-272','Wet mute · R616 · 0.9 µF · 20 kHz'),
 ('target_mute_levels_r-1-272','Wet mute · R616 · 1.1 µF · 20 kHz'),
 ('spread_buried-1-272','R22 trial · 220 V · inner copper only'),
 ('spread_surface-1-272','R22 trial · 220 V · outer copper only'),
 ('spread_mixed-1-272','R22 trial · 220 V · inner and outer copper'),
 ('spread_pair-1-272','R21 and R22 · 220 V · two outer patches per resistor'),
 ('spread_pair-1-102','R21 and R22 · 132 V · two outer patches per resistor'),
 ('spread_pair-0.5-272','R21 and R22 · 220 V · fine grid'),
 ('target_leads-0.5-272','220 V · axial leads · fine grid'),
 ('target_leads-0.5-102','132 V · axial leads · fine grid'),
 ('spread_pair-0.5-102','R21 and R22 · 132 V · fine grid'),
 ('target_leads-0.5-453','242 V · axial leads · fine grid'),
 ('spread_pair-0.5-453','R21 and R22 · 242 V · fine grid'),
 ('target-0.5-272','220 V · fine grid'),
 ('target-0.5-102','132 V · fine grid'),
 ('target-1-fault-both','Fault only · both feed resistors'),
 ('target-1-fault-R803','Fault only · R803 remains'),
 ('target-1-fault-R804','Fault only · R804 remains')]


def pack(x,relative=False):
    a=np.asarray(x)
    take=np.isfinite(a)
    assert a.ndim==2
    assert a[take].min()>=-.001 and a[take].max()<655.34
    quantum=max(float(a[take].max())/65534.,1.e-8) if relative else .01
    codes=np.rint(np.maximum(0,a)/quantum)
    data=np.where(take,codes,65535).astype('<u2')
    assert np.max(abs(data[take]*quantum-a[take]))<=.51*quantum
    return dict(w=a.shape[1],h=a.shape[0],quantum=quantum,raw=b64encode(data.tobytes()).decode('ascii'))


def fingerprints(log,fn):
    if fn.name not in log:log[fn.name]=sha(fn)


def response(src,log):
    f=src/'thermal-responses.json'
    table=read(f)
    fingerprints(log,f)
    assert not table['hardware_verified'] and not table['release']
    assert table['source_count']==len(table['rows'])==430
    assert table['reciprocal_error_K_W']<1.e-5
    keys=[k for tag,k in table['order']]
    matrix={}
    for (tag,k),r in zip(table['order'],table['rows'],strict=True):
        assert r['tag']==tag and r['ref']==k
        ix=keys.index(k)
        maps={}
        for board,q in r['board'].items():
            a=np.array(q['patch_K_W']).reshape(q['patch_shape'])
            a[a<0]=np.nan
            maps[board]=dict(**pack(a,True),peak=q['max_K_W'],peak_xy=q['xy_mm'])
        hottest=sorted([(y,other) for y,other in zip(r['lands_K_W'],keys,strict=True) if other!=k],reverse=True)
        matrix[k]=dict(tag=tag,at=r['heat_at'],self=r['lands_K_W'][ix],maps=maps,device=r['chip_K_W'],
             sink=r['sink_K_W'],near=[(b,y) for y,b in hottest[:4]])
    assert len(matrix)==430
    return dict(patch=table['patch_mm'],items=matrix)


def point(row,x,parts):
    if row.get('event'):
        power=row['isolated_part_W'][x]
        details=dict(W=power,type='fault' if power is not None else 'excluded',A=None,
            note='Held 13.2 V supply. Use the separate single-fault record. No interruption or normal heat.' if power is not None else
                 'Other sources excluded in this fault-only calculation.')
    else:
        q=parts[x]
        details={k:q[k] for k in ('W','A','type','note')}
        details['basis']=q['inputs']
    details.update(row['land_C'][x])
    if x in row.get('devices',{}):
        q=row['devices'][x]
        details['body']={k:q[k] for k in ('body_C','pad_C','to_pad_W','to_air_W','to_under_W')}
    return details


def scenario(rec,folder,k,title,position):
    assert not rec['release'] and not rec['hardware_verified']
    assert abs(rec['conservation_error_W'])<1.e-6
    assert len(rec['land_C'])==430
    air=rec['condition']['air']
    keys=rec.get('parts',{})
    points={ref:point(rec,ref,keys) for ref in rec['land_C']}
    routes={}
    for tag,web in rec['paths'].items():
        routes[tag]={n:dict(W=q.get('local_W',q['W']),A=q['A'],method=q['mode'],start=q['path']['anchor'],
                poles=q['path']['sinks_A']) for n,q in web.items()}
    overlay={}
    path=folder/rec['contours']
    assert sha(path)==rec['contours_hash']
    with np.load(path) as fields:
        for tag,v in rec['board'].items():
            for side in ('front','back'):
                key=tag+'_'+side
                a=fields[key].astype(float)
                b=v[side]
                assert abs(np.nanmax(a)-b['peak_C'])<.001
                overlay[key]=dict(**pack(a),peak=b['peak_C'],xy=b['xy_mm'],mean=b['mean_C'],p95=b['p95_C'])
    if rec.get('event'):
        combined=rec['totals']['combined_W']
    else:
        combined=rec['watts']['net_in'] if 'watts' in rec else rec['totals']['combined_W']
    info=rec.get('input',{})
    flux=rec['heat_flow']
    assert set(flux)==set(NAMES)
    for tag,v in flux.items():
        assert len(v['gap_to_next_foil'])=={'main':5,'power':7,'reverb':3}[tag]
        assert v['w']*v['h']==len(v['rows'])
        assert v['cell_balance_error_W']<1.e-8 and v['tile_balance_error_W']<1.e-9
    if 'watts' in rec:
        z=rec['watts']
        reject=dict(z['external'])
        reject['device_air']=z['direct_air_other']+z['axial_air']
        assert z['other_input']==0
    else:
        reject=dict(rec['balance']['boundaries_W'])
        reject['device_air']=rec['totals']['direct_to_air_W']
    assert abs(sum(reject.values())-combined)<1.e-6
    links=dict(contacts=rec['balance']['solid'],radiation=rec['balance']['radiant'])
    for v in links.values():
        for r in v.values():assert abs(r['net_W']-r['forward_W']+r['reverse_W'])<1.e-8
    sums={}
    for tag in NAMES:
        parts=[points[r]['W'] for r,p in position.items() if p['board']==tag]
        copper=sum(v['W'] or 0. for v in routes[tag].values())
        sums[tag]=dict(parts=sum(v or 0. for v in parts),copper=copper,open=sum(points[r]['type'] in ('open','excluded') for r,p in position.items() if p['board']==tag))
    assert abs(sum(v['parts']+v['copper'] for v in sums.values())-combined)<1.e-6
    return dict(title=title,maps=overlay,mm=rec['mm'],air=air,parts=points,totals=sums,source='evidence/thermal-'+k+'.json',
        loss=combined,heatSink=rec['balance']['sinks_C'],junction=rec['balance']['junction_C'],traces=routes,
        flow=flux,rejected=reject,links=links,fault=rec.get('event'),model=rec['condition'],input=info,external=rec.get('external'))


def export(src=E,cases=STANDARD,initial=False):
    log={}
    pos={v['ref']:v for v in positions().values() if v['kind']!='mount'}
    assert len(pos)==430
    circuits,_=circuit_index()
    sources={}
    if src.resolve()==E.resolve():
        src_data=src/'thermal-sources.json'
        fingerprints(log,src_data)
        saved=read(src_data)
        assert not saved['hardware_verified'] and not saved['release'] and circuits==saved['circuits']
        assert all(sha((HERE.parent/'heat'/k if k.endswith('.py') else src/k))==v for k,v in saved['inputs'].items())
        assert saved['initial']==initial
        assert set(saved['cases'])=={'target-1-'+i for i in (INITIAL if initial else IDS)}
        for name,row in saved['cases'].items():
            sources[name]=row['rise']
    profiles={}
    for k,title in cases:
        fn=src/f'thermal-{k}.json'
        fingerprints(log,fn)
        obj=read(fn)
        if obj.get('test_only'):assert src.resolve()!=E.resolve()
        profiles[k]=scenario(obj,src,k,title,pos)
        if obj.get('stress'):profiles[k]['stress']=obj['stress']
        if k.startswith('spread_'):
            assert k==f"spread_{obj['change']['version']}-{obj['mm']:g}-{obj['input']['index']}"
            profiles[k]['patchKind']=obj['change']['version']
            new=obj['change']['change']
            assert all(v['outlines_mm'] and v['additional_mm2']>2 for v in new.values())
            profiles[k]['extraCopper']=new
    q=response(src,log)
    assert set(q['items'])==set(pos)
    header=dict(inputs=log,reader=sha(Path(__file__)),source={k:sha(pcb(k)) for k in NAMES},release=False,hardware_verified=False)
    assert all(k in profiles for k in sources)
    for k,v in sources.items():
        for ref,p in profiles[k]['parts'].items():assert abs(p['mean_C']-v[ref]['mean_C'])<1.e-6
    data=dict(**header,initial=initial,profiles=profiles,influence=q,circuits=circuits,sources=sources)
    f=src/'heat-data.js'
    f.write_text('window.B1_HEAT='+json.dumps(data,separators=(',',':'),ensure_ascii=False,allow_nan=False)+';\n')
    print('thermal_data.py',len(profiles),'cases',len(pos),'locations',f.stat().st_size,'bytes',flush=True)


if __name__=='__main__':
    if '--available' in sys.argv:
        selected=[pair for pair in STANDARD if (E/('thermal-'+pair[0]+'.json')).is_file()]
        export(cases=selected,initial=read(E/'thermal-sources.json')['initial'])
    elif '--initial' in sys.argv:
        cases={'target-1-'+i for i in INITIAL}
        cases.update(['target-1-fault-'+k for k in ('both','R803','R804')])
        cases.add('target_leads-1-272')
        selected=[pair for pair in STANDARD if pair[0] in cases]
        assert len(selected)==len(cases)
        export(cases=selected,initial=True)
    else:export()
