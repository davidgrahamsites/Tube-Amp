"""Verify each saved KiCad project. Stop if the source, placement or routing record moved."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
from math import hypot
from assemble import IO,read,pcb,E,dump,k,sha,NAMES
from paths import cli,footprint


def load(tag):
    data=read(E/(tag+'-native.json'))
    assert data['stage']=='routed' and data['pcb_hash']==sha(pcb(tag))
    for ext in ('.kicad_pcb','.kicad_pro','.kicad_dru'):
        assert data[ext]==sha(pcb(tag,ext)),(tag,ext)
    for key,suffix in [('placed','placement'),('route','routing'),('source_hash','source')]:
        assert data[key]==sha(E/(tag+'-'+suffix+'.json')),(tag,key)
    parts=read(E/(tag+'-source.json'))
    place=read(E/(tag+'-placement.json'))
    plan=read(E/(tag+'-routing.json'))
    assert not (parts['erc'] or place['issues'] or plan['missed'])
    assert plan['placement']==data['placed'] and plan['source']==data['source_hash']
    for name,h in parts['inputs'].items():
        assert sha(pcb(tag).parent/name)==h,(name,'schematic')
    for key,h in parts['packages'].items():
        assert sha(footprint(key))==h,(key,'footprint')
    design=read(pcb(tag,'.kicad_pro'))['board']['design_settings']
    assert not design['drc_exclusions']
    board=k.LoadBoard(str(pcb(tag)))
    assert board.GetCopperLayerCount()==data['layers']==read(IO/'datum.json')[tag]['layers']
    return board,data,parts,place,plan


def placement(board,data,parts,place):
    catalog=parts['positions']
    shown=Counter()
    pins=Counter()
    contacts=Counter()
    multiple={}
    labels=data['markings']['refs']
    marks=data['markings']['pin_one']
    assert all(marks.values()) and all(labels.values())
    assert len(board.GetFootprints())==len(labels)==len(catalog)==data['footprints']
    for fp in board.GetFootprints():
        ref=fp.GetReference()
        title=fp.Reference()
        entry=catalog[ref]
        assert entry['value']==fp.GetValue(),ref
        fid=fp.GetFPID()
        assert entry['footprint']==str(fid.GetLibNickname())+':'+str(fid.GetLibItemName()),ref
        assert title.IsVisible() and title.GetText()==ref,ref
        x,y,a,*_=place['origins'][ref]
        assert hypot(*(c-d for c,d in zip(k.ToMM(fp.GetPosition()),(x,y))))<.00001,ref
        assert abs((fp.GetOrientationDegrees()-a+180)%360-180)<1e-4,ref
        side,u,v,angle,h=labels[ref]
        assert hypot(*(c-d for c,d in zip(k.ToMM(title.GetPosition()),(u,v))))<.00001,ref
        assert title.GetLayer()==(k.F_SilkS if side=='F' else k.B_SilkS)
        assert title.IsMirrored()==(side=='B')
        shown[side]+=1
        raw={}
        landed=Counter()
        for p in fp.Pads():
            key=p.GetNumber()
            if not key:continue
            val=p.GetNetname()
            val='' if val.startswith('unconnected-(') else val
            assert key not in raw or raw[key]==val
            raw[key]=val
            if val and (p.IsOnLayer(k.F_Mask) or p.IsOnLayer(k.B_Mask) or p.GetDrillSize().x):
                contacts[val]+=1
                landed[key]+=1
        for number,v in raw.items():
            if v and not landed[number]:
                assert ref=='NT630',(ref,number)
                contacts[v]+=1
        for number,n in landed.items():
            if n>1:multiple[ref+'.'+number]=n
        assert raw==entry['pins'],(ref,raw,entry['pins'])
        pins.update(v for v in raw.values() if v)
    assert set(pins)==set(contacts)
    assert sum(contacts.values())==sum(pins.values())+sum(n-1 for n in multiple.values())
    return dict(parts=len(labels),labels=dict(shown),pin_one=len(marks),assigned_pins=sum(
           len(e['pins']) for e in catalog.values()),nets=len(pins),pin_connections=sum(pins.values())-len(pins),
           repeated_contacts=dict(sorted(multiple.items())),connections=sum(contacts.values())-len(contacts))


def copper(board,plan):
    vias=0
    length=Counter()
    for t in board.GetTracks():
        if isinstance(t,k.PCB_VIA):vias+=1
        else:length[board.GetLayerName(t.GetLayer())]+=k.ToMM(t.GetLength())
    assert vias==len(plan['vias']) and len(board.GetTracks())-vias==len(plan['tracks'])
    area=[]
    for zone in board.Zones():
        if zone.GetIsRuleArea():continue
        assert zone.GetFilledArea()>0
        area.append(dict(layer=board.GetLayerName(zone.GetLayer()),name=zone.GetNetname(),
                         filled_mm2=round(zone.GetFilledArea()*1e-12,4)))
    assert len(area)==len(plan['recipe']['plane_layers'])+len(plan['recipe'].get('pours',{}))+len(plan['recipe'].get('flood',{}))
    return dict(track_mm={n:round(v,3) for n,v in sorted(length.items())},tracks=len(plan['tracks']),
           vias=vias,planes=sorted(area,key=lambda r:r['layer']))


def check(tag,work):
    board,d,parts,place,plan=load(tag)
    out=dict(tag=tag,pcb_hash=sha(pcb(tag)),native_hash=sha(E/(tag+'-native.json')),
             layers=d['layers'],source_pages=len(parts['inputs']),packages=len(parts['packages']))
    out.update(placement(board,d,parts,place))
    out.update(copper(board,plan))
    p=work/(tag+'-check.json')
    cli('sch','erc','--format','json','--severity-all','-o',p,pcb(tag,'.kicad_sch'))
    result=read(p)
    out['erc']=[v for s in result['sheets'] for v in s['violations']]
    assert not out['erc'],out['erc'][:2]
    cli('pcb','drc','--format','json','--all-track-errors','--schematic-parity','-o',p,pcb(tag))
    drc=read(p)
    assert not (drc['ignored_checks'] or drc['schematic_parity'] or drc['unconnected_items'] or drc['violations']),drc
    assert sorted(drc['included_severities'])==['error','warning']
    assert out['pcb_hash']==sha(pcb(tag))
    drc.pop('date',None)
    out.update(drc=drc,hardware_verified=False,release=False)
    print(tag,out['parts'],out['connections'],out['labels'],out['planes'],flush=True)
    dump(E/(tag+'-audit.json'),out)


if __name__=='__main__':
    with TemporaryDirectory() as work:
        for tag in (sys.argv[1:] or NAMES):
            check(tag,Path(work))
