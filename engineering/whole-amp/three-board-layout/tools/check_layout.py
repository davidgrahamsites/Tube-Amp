"""Read the saved boards, audit migration and run KiCad DRC. Writes compact review evidence."""
from copper_paths import shortest, track_graph
import rectifier_copper
import control_routes
import check_bank_interface
import check_keyed_entry
import aux_rail_copper
import anode_links
import main_selector
import preamp_routes
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess
import tempfile
import pcbnew as k
import bias_network
import relay_driver_copper
import u5_output_copper
from place import BASE, REVERB, SIZES, FEEDS, ROOT
from relay_channels import channels
from reverb_routing import HEADERS, RECOVERED_PORT, check_interface, local_copper

# RENEGADE_LAYOUT names another three-board-layout folder, such as an earlier checkout, to check in place.
MODULE=Path(os.environ.get('RENEGADE_LAYOUT',ROOT/'three-board-layout')).resolve()
BOARDS=MODULE/'boards'
CLI=os.environ.get('KICAD_CLI','/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# CB-139 moves the reservoir off the board. The source placeholders are matched here and must stay absent.
REMOVED={'C201':('1000u','Capacitor_THT:CP_Radial_D16.0mm_P7.50mm',[('1','CTRL_RAW',1200000,1200000),('2','GND',1200000,1200000)]),
         'C208':('1000u','Capacitor_THT:CP_Radial_D16.0mm_P7.50mm',[('1','GND',1200000,1200000),('2','NEG_RAW',1200000,1200000)])}


# The keyed 5+2 entry replaces the two soldered winding pads. On a board with JC021 and JC022 they must be absent.
KEYED_REMOVED={'JC008':('CTRL_AC1','Renegade_Whole:WirePad_1.3mm',[('1','CTRL_AC1',1300000,1300000)]),
               'JC009':('CTRL_AC2','Renegade_Whole:WirePad_1.3mm',[('1','CTRL_AC2',1300000,1300000)])}


def signature(f, legacy=False):
    pads=[]
    for p in f.Pads():
        net=p.GetNetname()
        if legacy and f.GetReference() in ('U5','C205') and net=='+12V':
            net='U5_FILTERED_IN'
        if legacy and f.GetReference()=='C202' and net=='CTRL_RAW':
            net='U4_FILTERED_IN'
        pads.append((p.GetNumber(),net,p.GetDrillSize().x,p.GetDrillSize().y))
    return (f.GetValue(),f.GetFPIDAsString(),sorted(pads))


def migrated_switch_pads(footprints):
    if not control_routes.keyed_switch_inputs(footprints):
        return {}
    removed = {}
    for net, (old, new) in control_routes.SWITCH_PORTS.items():
        if net.startswith('PEDAL_'):
            value, pattern, drill = 'B2B-PH-K-S(LF)(SN)', 'JST_PH_B2B-PH-K_1x02_P2.00mm_Vertical', 750000
        else:
            value, pattern, drill = 'B2B-XH-A(LF)(SN)', 'JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical', 1000000
        assert signature(footprints[new]) == (
            value, 'Connector_JST:' + pattern, [('1', net, drill, drill), ('2', 'GND', drill, drill)]
        ), new
        removed[old] = (net, 'Renegade_Whole:WirePad_1.3mm', [('1', net, 1300000, 1300000)])
    return removed


def verify():
    results={}
    connections=defaultdict(set)
    sources={}
    new={ref:list(pair[1:]) for ref,pair in FEEDS.items()}
    new.update({ref:list(nets) for ref,_,_,_,_,nets in channels()})
    outline=json.loads((MODULE/'chassis.json').read_text())['main_outline_xy']
    sizes={**SIZES,'Main':tuple(map(max,zip(*outline)))}
    for name,(width,height) in sizes.items():
        fn=BOARDS/('Renegade_'+name+'.kicad_pcb')
        board=k.LoadBoard(str(fn))
        edges=board.GetBoardEdgesBoundingBox()
        assert abs(edges.GetWidth()/1e6-width)<0.06 and abs(edges.GetHeight()/1e6-height)<0.06
        fps={f.GetReference():f for f in board.GetFootprints()}
        assert len(fps)==len(list(board.GetFootprints()))
        keyed=name=='PowerControl' and check_keyed_entry.present(board)
        selector=name=='Main' and main_selector.present(board)
        uuids=re.findall(r'\(uuid "([^"]+)"\)',fn.read_text())
        assert len(uuids)==len(set(uuids)), name
        removed_switches=migrated_switch_pads(fps) if name=='PowerControl' else {}
        expected={new for old,new in control_routes.SWITCH_PORTS.values() if old in removed_switches}
        route={}
        labels=['Power','Control'] if name=='PowerControl' else [name]
        for label in labels:
            parent=REVERB if label=='Reverb' else BASE
            path=parent/('Renegade_'+label+'.kicad_pcb')
            source=k.LoadBoard(str(path))
            sources[str(path.relative_to(ROOT))]=digest(path)
            for f in source.GetFootprints():
                ref=f.GetReference()
                if label=='Control' and ref in {'H1','H2','H3','H4','U4','U6'}: continue
                if label=='Control' and ref in REMOVED:
                    assert signature(f)==REMOVED[ref] and ref not in fps,ref
                    continue
                if label=='Control' and ref in removed_switches:
                    assert signature(f)==removed_switches[ref] and ref not in fps,ref
                    continue
                if label=='Control' and keyed and ref in KEYED_REMOVED:
                    assert signature(f)==KEYED_REMOVED[ref] and ref not in fps,ref
                    continue
                assert ref not in expected and ref in fps
                expected.add(ref)
                if (label=='Reverb' and ref in HEADERS) or (label=='Main' and ref=='JM036'):
                    # The replacement header and every pad are audited by check_interface.
                    continue
                original = signature(f, True)
                if selector and ref in main_selector.MIGRATED:
                    original = main_selector.migrate(ref, original)
                if label=='Reverb' and ref in ('C601','R612','R601'):
                    value, package, pins = original
                    pins = [(n, RECOVERED_PORT if net=='FX_RETURN' else net, dx, dy)
                            for n,net,dx,dy in pins]
                    original = ('1.37M' if ref=='R601' else value, package, pins)
                if label=='Control' and ref=='C214':
                    assert original[:2]==('10u','Renegade_Selected:Panasonic_EEUFR1H100')
                    original=('22u','Renegade_Trial:Panasonic_EEUFR1H220',original[2])
                if label=='Control' and ref in rectifier_copper.REFS:
                    cathode,anode=rectifier_copper.LEGACY_ELECTRODES[ref]
                    assert original[0]=='1N4007' and original[1].startswith('Diode_THT:D_DO-41')
                    assert [(n,net) for n,net,_,_ in original[2]]==[('1',cathode),('2',anode)]
                    # Either surface package is compared with its own library in rectifier_copper.
                    continue
                assert original == signature(fps[ref]),(label,ref)
        if name=='PowerControl':
            if 'D209' in fps:
                route['u5_output'] = u5_output_copper.measure(board)
                bias_nets = {track.GetNetname() for track in board.GetTracks()}
                if 'BIAS_RAW' in bias_nets:
                    route['bias_filter'] = u5_output_copper.bias_paths(board)
                if 'BIAS_OUT' in bias_nets:
                    route['bias_network'] = bias_network.verify(board)
                if 'MAIN_REG_OUT' in bias_nets or 'BYPASS_REG_OUT' in bias_nets:
                    route['relay_current_sources'] = relay_driver_copper.verify(board)
                expected.add('D209')
            for ref,nets in new.items():
                assert {p.GetNumber():p.GetNetname() for p in fps[ref].Pads()}=={str(i+1):v for i,v in enumerate(nets)},ref
            expected.update(new)
            if keyed:
                entry=check_keyed_entry.verify(board,fn)
                route['variant']=entry['variant']
                route['keyed_entry']=dict(pins={ref:{p['pin']:p['net'] for p in h['pins']} for ref,h in entry['headers'].items()},
                                          branches=entry['branches'],vias_by_net=entry['vias_by_net'])
                expected.update(check_keyed_entry.PARTS)
            else:
                route['variant']='CB-144 four-diode board with soldered winding pads and five FASTON tabs'
                route['bank_interface']=check_bank_interface.verify(board,fn)['branches']
                expected.update(check_bank_interface.TABS)
            for ref in ('H5','H6'):
                pad=next(iter(fps[ref].Pads()))
                assert pad.GetAttribute()==k.PAD_ATTRIB_NPTH and pad.GetDrillSize().x==3200000
                expected.add(ref)
        if name=='Main':
            expected.update(('JM901','U901','R908','R909','R910','R911','C903','C904','JM902','JM903','R100'))
            if selector:
                expected.update(main_selector.parts())
            wanted={frozenset((tuple(a),tuple(b))) for a,b in zip(outline,outline[1:]+outline[:1])}
            def xy(point): return (point.x/1e6,point.y/1e6)
            actual={frozenset((xy(s.GetStart()),xy(s.GetEnd()))) for s in board.GetDrawings() if s.GetLayer()==k.Edge_Cuts}
            assert actual==wanted,(actual,wanted)
            for i in range(801,805):
                ref='C'+str(i)
                ps=list(fps[ref].Pads())
                assert Counter((p.GetNumber(),p.GetNetname()) for p in ps)=={('1','PA340_RAIL'):2,('2','PA_LOCAL_RETURN'):2}
                assert len({p.GetPosition().x for p in ps})==2 and len({p.GetPosition().y for p in ps})==2
                assert (max(p.GetPosition().x for p in ps)-min(p.GetPosition().x for p in ps),max(p.GetPosition().y for p in ps)-min(p.GetPosition().y for p in ps))==(37500000,10200000)
                expected.add(ref)
        assert set(fps)==expected
        tracks=list(board.GetTracks())
        for net in {p.GetNetname() for p in board.GetPads()}-{''}:
            connections[net].add(name)
        with tempfile.TemporaryDirectory() as d:
            report=Path(d)/'drc.json'
            subprocess.run([CLI,'pcb','drc','--format','json','--severity-all','--all-track-errors','-o',str(report),str(fn)],check=True,stdout=subprocess.DEVNULL)
            native=json.loads(report.read_text())
        counts=Counter(item['type'] for item in native['violations'])
        if name=='PowerControl':
            assert set(counts) <= {'missing_courtyard'}, counts
            if keyed:
                # Lands and electrode nets only. The entry routes are measured in keyed_entry above.
                route['rectifier_package']=rectifier_copper.lands(board)
            else:
                route['rectifier_copper_mm']=rectifier_copper.verify(board)
            if len(rectifier_copper.package(board)[1]['anodes'])==2:
                route['anode_links']=anode_links.verify(board,fn)
            foil=re.findall(r'\(layer "([FB]\.Cu)"\s*\(type "copper"\)\s*\(thickness ([\d.]+)\)',fn.read_text())
            assert {layer:float(thick) for layer,thick in foil}=={'F.Cu':.070,'B.Cu':.070}
            route['external_copper_um']={layer:round(1000*float(thick)) for layer,thick in foil}
            for ref,value,mpn in [('R801','5.6R AC05','AC05000005608JAC00'),('R802','1.6R AC05','AC05000001608JAC00')]:
                assert fps[ref].GetFieldText('Selected_MPN')==mpn
                assert fps[ref].GetValue()==value
                p1,p2=[fps[ref].FindPadByNumber(n) for n in ('1','2')]
                assert (p1.GetPosition()-p2.GetPosition()).EuclideanNorm()==25400000 and p1.GetDrillSize().x>=1000000
            mp,mgraph=track_graph(board,[t for t in tracks if t.GetNetname()=='U4_FEED_MID'])
            midpoint=shortest(mp,mgraph,('R801','2'),('R802','1'))
            assert 4.6<midpoint<5 and not any('[U4_FEED_MID]' in i['description'] for v in native['unconnected_items'] for i in v['items'])
            route['U4_feed_midpoint_mm']=midpoint
            if any(t.GetNetname() == 'U4_FILTERED_IN' for t in tracks):
                joins = aux_rail_copper.joined(board, aux_rail_copper.islands(board))
                assert all(joins.values()), joins
                route['auxiliary_rail_joins'] = aux_rail_copper.TERMINALS
            pins={'U7':['GND','NEG_RAW','-15V'],'D208':['-15V','NEG_RAW'],
                  'C212':['GND','NEG_RAW'],'C213':['GND','-15V'],'C214':['GND','-15V']}
            for ref,nets in pins.items():
                assert [fps[ref].FindPadByNumber(str(i)).GetNetname() for i in range(1,len(nets)+1)]==nets,ref
            cap=fps['C214']
            assert cap.GetFieldText('Selected_MPN')=='EEUFR1H220'
            library=MODULE/'packages/Renegade_Trial.pretty'
            part=k.FootprintLoad(str(library),'Panasonic_EEUFR1H220')
            for fp in (cap,part):
                p1,p2=(fp.FindPadByNumber(n) for n in ('1','2'))
                assert (p1.GetPosition()-p2.GetPosition()).EuclideanNorm()==2000000
                assert p1.GetDrillSize().x==p2.GetDrillSize().x==850000
            pad_nodes,network=track_graph(board,tracks)
            links=[('C212.2','U7.2',6.5),('C212.1','U7.1',6.5),('C214.2','U7.3',6.5),
                   ('C214.1','U7.1',12),('C213.2','U7.3',15),('C213.1','U7.1',6),
                   ('D208.1','C214.2',11),('D208.2','C212.2',14)]
            lengths={}
            for a,b,limit in links:
                length=shortest(pad_nodes,network,tuple(a.split('.')),tuple(b.split('.')))
                assert 0<length<=limit,(a,b,length)
                lengths[a+' to '+b]=length
            route['negative_regulator_local_copper_mm']=lengths
            if any(t.GetNetname() in ('RESET_CT','CLK_CH','CLK_REV') for t in tracks):
                route['socket_logic']=control_routes.verify(board)
        if name=='Main':
            assert set(counts) <= {'missing_courtyard'}, counts
            assert not any('[MIX_OUT]' in i['description'] for item in native['unconnected_items'] for i in item['items'])
            assert any(t.GetNetname()=='MIX_OUT' for t in tracks)
            pad_nodes,network=track_graph(board,tracks)
            links=[('U901.2','R910.1'),('R910.1','R909.2'),('R910.2','R911.1'),('R911.2','U901.6'),
                   ('R908.2','U901.3'),('C903.1','U901.7'),('C904.1','U901.4'),('C903.2','C904.2'),('R909.1','C904.2')]
            lengths={a+' to '+b:shortest(pad_nodes,network,tuple(a.split('.')),tuple(b.split('.'))) for a,b in links}
            assert lengths['C903.1 to U901.7']<=3.2 and lengths['C904.1 to U901.4']<=3.2
            route['receiver_local_copper_mm']=lengths
            panel_paths=[('JM902.5','R100.1'),('R100.1','R908.1'),('JM902.2','JM902.4'),('JM902.4','R909.1'),
                         ('R100.2','C904.2'),('JM903.1','U901.7'),('JM903.2','C904.2'),('JM903.3','U901.4')]
            route['panel_and_supply_copper_mm']={a+' to '+b:shortest(pad_nodes,network,tuple(a.split('.')),tuple(b.split('.'))) for a,b in panel_paths}
            for ref in ('JM902','JM903'):
                fp=fps[ref]
                assert fp.GetFPIDAsString().startswith('Connector_JST:JST_XH_B')
                pitch=fp.FindPadByNumber('2').GetPosition()-fp.FindPadByNumber('1').GetPosition()
                assert pitch.EuclideanNorm()==2500000,ref
            if any(t.GetNetname() == 'DR_TREBLE_TOP' for t in tracks):
                route['preamp_signal_and_ground_mm'] = preamp_routes.verify(pad_nodes,network)
            if selector:
                route['selector']=main_selector.verify(board,fn,native,CLI)
        if name=='Reverb':
            route=local_copper(board)
            route.update(check_interface(board, native))
        else:
            assert not set(counts)&{'shorting_items','clearance','courtyards_overlap','copper_edge_clearance','invalid_outline'},counts
        results[name]=dict(board=str(fn),project=str(fn.with_suffix('.kicad_pro')),rules=str(fn.with_suffix('.kicad_dru')),
                           size_mm=[width,height],sha256=digest(fn),footprints=len(fps),pads=len(list(board.GetPads())),
                           tracks=len(tracks),zones=board.GetAreaCount(),unconnected=len(native['unconnected_items']),drc=dict(sorted(counts.items())),**route)
    candidate=REVERB/'Renegade_Reverb.kicad_pcb'
    sources['pcb-measured-r/boards/Renegade_Reverb.kicad_pcb']=digest(BASE/candidate.name)
    keyed='keyed_entry' in results['PowerControl']
    checkpoint='CB-155' if 'socket_logic' in results['PowerControl'] else ('CB-147' if keyed else 'CB-144')
    if results['Main'].get('selector',{}).get('relay_copper_mm'):
        checkpoint='CB-156'
    if results['PowerControl'].get('socket_logic',{}).get('feed_and_switch_paths_verified'):
        checkpoint='CB-157'
    if results['PowerControl'].get('socket_logic',{}).get('coil_driver_paths_mm'):
        checkpoint='CB-161'
    if results['PowerControl'].get('socket_logic',{}).get('switch_input_paths_mm'):
        checkpoint='CB-163'
    if results['Main'].get('preamp_signal_and_ground_mm'):
        checkpoint='CB-165'
    if 'C204.1' in results['PowerControl'].get('socket_logic',{}).get('coil_supply',{}).get('paths_mm',{}).get('+12V',{}):
        checkpoint='CB-169'
    if 'JC023.2' in results['PowerControl'].get('socket_logic',{}).get('switch_input_paths_mm',{}).get('GND',{}):
        checkpoint='CB-172'
    if 'auxiliary_rail_joins' in results['PowerControl']:
        checkpoint='CB-174'
    legs=results['PowerControl'].get('socket_logic',{}).get('switch_filter_legs',{})
    if legs and max(v['signal_mm'] for v in legs.values())<65 and max(v['return_mm'] for v in legs.values())<50:
        checkpoint='CB-176'
    if 'u5_output' in results['PowerControl']:
        checkpoint='CB-183'
    if 'bias_filter' in results['PowerControl']:
        checkpoint='CB-184'
    if 'bias_network' in results['PowerControl']:
        checkpoint='CB-185'
    if 'relay_current_sources' in results['PowerControl']:
        checkpoint='CB-191'
    return dict(checkpoint=checkpoint,variant=results['PowerControl']['variant'],native_placement=True,routing_complete=False,hardware_verified=False,
                fabrication_release=False,sources=sources,boards=results,
                shared_net_names={n:sorted(bs) for n,bs in sorted(connections.items()) if len(bs)>1})


if __name__=='__main__':
    result=verify()
    # draw_layout and check_chassis consume the current placement receipt.
    receipt='placement-checks.json'
    (MODULE/'review'/receipt).write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result['boards'],indent=1))
