"""Populate the KiCad board with native library parts and their schematic identities."""
import sys
from pathlib import Path
import xml.etree.ElementTree as ET
from uuid import uuid5,NAMESPACE_URL
from tempfile import TemporaryDirectory
import pcbnew as k

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'capture'))
from paths import cli,pcb,BASE,E,read,dump,sha,NAMES
from shapes import load_fp
from perimeter import inset

IO=BASE/'placement'


def mm(point):
    return k.VECTOR2I_MM(*point)


def stamp(name):
    return k.KIID(str(uuid5(NAMESPACE_URL,'renegade/b1/'+name)))


def source(tag,folder):
    name=pcb(tag,'.kicad_sch')
    check=read(E/(tag+'-source.json'))
    assert not check['erc']
    assert all(sha(name.parent/f)==h for f,h in check['inputs'].items())
    xml=folder/(tag+'-native.xml')
    cli('sch','export','netlist','--format','kicadxml','-o',xml,name)
    tree=ET.parse(xml)
    comp={s.get('ref'):s for s in tree.findall('components/comp') if not s.findall("property[@name='exclude_from_board']")}
    assert set(comp)==set(check['positions'])
    by_ref={r:{} for r in comp}
    for net in tree.findall('nets/net'):
        for pin in net.findall('node'):
            r=pin.get('ref')
            if r not in comp:continue
            by_ref[r][pin.get('pin')]=(net.get('name'),pin.get('pinfunction',''),pin.get('pintype','passive'))
    return comp,by_ref


def populate(board,tag,comp,by_ref,placement):
    assert set(placement)==set(comp),(set(comp)-set(placement),set(placement)-set(comp))
    nets={}
    for key in sorted({p[0] for r in by_ref.values() for p in r.values()}):
        net=k.NETINFO_ITEM(board,key)
        board.Add(net)
        nets[key]=net
    for ref,c in sorted(comp.items()):
        fp=load_fp(c.findtext('footprint'))
        fp.SetReference(ref)
        fp.SetValue(c.findtext('value'))
        path=k.KIID_PATH()
        ids=c.find('sheetpath').get('tstamps').strip('/').split('/')+[c.findtext('tstamps').split()[0]]
        for value in ids:
            if value:path.push_back(k.KIID(value))
        fp.SetPath(path)
        props={n.get('name'):n.get('value') for n in c.findall('property')}
        fp.SetExcludedFromBOM('exclude_from_bom' in props)
        fp.SetDNP('dnp' in props)
        for field in c.findall('fields/field'):
            key=field.get('name')
            if key in ('Footprint','Value','Reference'):continue
            prior=fp.GetField(key)
            if prior is not None:
                prior.SetText(field.text or '')
            elif field.text:
                fp.SetField(key,field.text)
                fp.GetField(key).SetVisible(False)
        fp.SetSheetname(props.get('Sheetname',''))
        fp.SetSheetfile(props.get('Sheetfile',''))
        fp.SetUuid(stamp(tag+'/'+ref))
        board.Add(fp)
        for i,pad in enumerate(fp.Pads()):
            pad.SetUuid(stamp(tag+'/'+ref+'/pad/'+str(i)))
            if pad.GetNumber():
                net,fn,kind=by_ref[ref][pad.GetNumber()]
                pad.SetNet(nets[net])
                pad.SetPinFunction(fn)
                pad.SetPinType(kind)
        x,y,angle,*side=placement[ref]
        fp.SetPosition(mm((x,y)))
        if side and side[0]=='B':fp.Flip(fp.GetPosition(),k.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(angle)
        fp.Value().SetVisible(False)
        fp.Reference().SetVisible(False)
    assert len(board.GetFootprints())==len(comp)
    return nets


def edges(board,tag,data):
    shape=data['outline']
    for i,(a,b) in enumerate(zip(shape,shape[1:]+shape[:1])):
        g=k.PCB_SHAPE(board)
        g.SetShape(k.SHAPE_T_SEGMENT)
        g.SetStart(mm(a))
        g.SetEnd(mm(b))
        g.SetLayer(k.Edge_Cuts)
        g.SetWidth(k.FromMM(.05))
        g.SetUuid(stamp(tag+'/edge/'+str(i)))
        board.Add(g)


def perimeters(board,tag,data):
    # Closed offsets of the external perimeter. Treat each step as a square corner.
    for d in (2.5,5.5):
        path=inset(data['outline'],d)
        zone=k.ZONE(board)
        zone.SetZoneName('Inset'+str(int(10*d)))
        zone.SetIsRuleArea(True)
        zone.SetLayerSet(k.LSET.AllCuMask(board.GetCopperLayerCount()))
        zone.SetDoNotAllowTracks(False)
        zone.SetDoNotAllowVias(False)
        zone.SetDoNotAllowPads(False)
        zone.SetDoNotAllowZoneFills(False)
        zone.SetDoNotAllowFootprints(False)
        zone.SetUuid(stamp(tag+'/rule/'+str(d)))
        profile=zone.Outline()
        profile.NewOutline()
        for p in path:profile.Append(mm(p))
        board.Add(zone)


def build(tag,placement,work):
    board=k.BOARD()
    data=read(IO/'datum.json')[tag]
    board.SetCopperLayerCount(data['layers'])
    title=board.GetTitleBlock()
    title.SetTitle('Renegade  /  '+dict(main='Main',reverb='Reverb',power='Power and Control')[tag])
    title.SetRevision('B1')
    title.SetDate('2026-12-26')
    title.SetComment(0,'ENGINEERING REVIEW ONLY     DO NOT FABRICATE OR POWER')
    edges(board,tag,data)
    perimeters(board,tag,data)
    components,nodes=source(tag,work)
    nets=populate(board,tag,components,nodes,placement)
    return board,nets


def test(tag,work):
    # External scratch only. Verify KiCad paths and native parity before placement.
    items=read(E/(tag+'-source.json'))['positions']
    staged={r:[20+20*(i%16),20+(i//16)*40,0] for i,r in enumerate(items)}
    board,nets=build(tag,staged,work)
    outfile=work/pcb(tag).name
    k.SaveBoard(str(outfile),board)
    test=k.LoadBoard(str(outfile))
    assert len(test.GetFootprints())==len(staged)
    print(tag,len(staged),len(nets),test.GetCopperLayerCount(),'layers in scratch',flush=True)


if __name__=='__main__':
    for arg in sys.argv[2:]:test(arg,Path(sys.argv[1]))
