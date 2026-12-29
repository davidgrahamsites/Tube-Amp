"""Create continuous ground layers and let KiCad refill through verified board rules."""
from assemble import k,mm,stamp,read
from paths import cli
from perimeter import inset


def apply(board,nets,tag,recipe,shape):
    layers=recipe.get('plane_layers',[1])
    ring=inset(shape,1.3)
    for index in layers:
        assert 0<index<board.GetCopperLayerCount()-1
        plane=k.ZONE(board)
        plane.SetLayer(getattr(k,'In'+str(index)+'_Cu'))
        plane.SetNet(nets['GND'])
        plane.SetZoneName('Ground '+str(index))
        plane.SetUuid(stamp(tag+'/plane/'+str(index)))
        plane.SetLocalClearance(k.FromMM(.35))
        plane.SetMinThickness(k.FromMM(.60 if tag=='reverb' else .4))
        plane.SetPadConnection(k.ZONE_CONNECTION_THT_THERMAL)
        plane.SetThermalReliefGap(k.FromMM(.45))
        plane.SetThermalReliefSpokeWidth(k.FromMM(.65))
        plane.SetIslandRemovalMode(k.ISLAND_REMOVAL_MODE_ALWAYS)
        contour=plane.Outline()
        contour.NewOutline()
        for p in ring:contour.Append(mm(p))
        board.Add(plane)
    supply={name:(layer,[(x,y),(u,y),(u,v),(x,v)]) for name,(layer,x,y,u,v) in recipe.get('pours',{}).items()}
    # Keep the direct rectifier bank feed. Parallel it with local foil on the same net.
    for name,spec in recipe.get('flood',{}).items():
        assert name not in supply
        supply[name]=spec
    for name,(layer,points) in supply.items():
        assert layer not in layers and 0<layer<board.GetCopperLayerCount()-1
        pour=k.ZONE(board)
        pour.SetLayer(getattr(k,'In'+str(layer)+'_Cu'))
        pour.SetNet(nets[name])
        pour.SetZoneName(name+' distribution')
        pour.SetUuid(stamp(tag+'/supply/'+str(layer)))
        pour.SetLocalClearance(k.FromMM(.35))
        pour.SetMinThickness(k.FromMM(.55))
        pour.SetPadConnection(k.ZONE_CONNECTION_THT_THERMAL)
        pour.SetThermalReliefGap(k.FromMM(.45))
        pour.SetThermalReliefSpokeWidth(k.FromMM(.7))
        pour.SetIslandRemovalMode(k.ISLAND_REMOVAL_MODE_ALWAYS)
        contour=pour.Outline()
        contour.NewOutline()
        for p in points:contour.Append(mm(p))
        board.Add(pour)
    return layers


def fill(scratch):
    book=scratch.parent.parent/'fp-lib-table'
    # The staging directory is one level below the final KiCad project.
    variable=chr(36)+'{KIPRJMOD}'
    (scratch.parent/book.name).write_text(book.read_text().replace(variable,variable+'/..'))
    f=scratch.with_suffix('.json')
    cli('pcb','drc','--refill-zones','--save-board','--format','json','--all-track-errors','-o',f,scratch)
    q=read(f)
    assert '(stackup' in scratch.read_text() and '(filled_polygon' in scratch.read_text()
    if q['violations'] or q['unconnected_items']:
        for row in q['violations'][:8]:
            print(row['type'],row['description'],[z['description'] for z in row['items']])
        raise ValueError(('Plane check',len(q['violations']),len(q['unconnected_items'])))
