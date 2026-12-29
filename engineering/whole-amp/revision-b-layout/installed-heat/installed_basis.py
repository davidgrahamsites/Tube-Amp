"""Join the changed LoopViz branches to the unchanged rows from the three checked controls."""
from pathlib import Path
import shutil, json
import numpy as np
import power_paths as power
import power_ground
import revised_main as main
import plug_paths as plug
from power_paths import sha,read,L,E,base as ref
stack=ref.stack
REVERB=power.M/'reverb/Reverb_B.kicad_pcb'
BOARDS={'power':power.POWER,'main':main.NATIVE,'reverb':REVERB}


def identities():
    source=read(power.SOURCE)
    ids={k:sha(v) for k,v in BOARDS.items()}
    assert ids=={k:r['board_hash'] for k,r in source['boards'].items()}
    assert ids['reverb']==sha(plug.BOARD)
    assert ids['power']==power.checked()
    return ids


def save(path,record):
    path.write_text(json.dumps(record,separators=(',',':'),allow_nan=False))


def update(folder,tag,paths,plane,changes,multi,file,prefix=''):
    checked=paths['pcb_hash']
    prior=paths['prior']
    assert checked==plane['pcb_hash']==sha(BOARDS[tag])
    assert plane['net_hash']==paths['copper']['GND']
    assert sha(file)==paths['table']
    assert not set(paths['changed']).intersection(ref.SERIES)
    source=main.grid.SOURCE if tag=='main' else folder
    foil=read(source/f'{tag}-foil.json')
    ports=read(source/f'{tag}-ports.json')
    for doc in (foil,ports):
        assert doc['pcb_hash']==prior and doc['revision']==paths['revision']
        doc.update(pcb_hash=checked,unchanged_rows_from=prior)
    assert set(changes)==set(paths['changed'])-{'GND'}
    assert set(changes)<=set(foil['groups'])
    foil['groups'].update(changes)
    foil['groups']['GND']={k:v for k,v in plane['group'].items() if k not in ('tile_W','hole_W_by_layer')}
    foil['groups']['GND']['tiles_from']=tag+'-plane.json'
    table=source/f'{tag}-ports.npz'
    assert sha(table)==ports['basis_file_hash']
    assert set(multi)==set(ports['groups']).intersection(changes)
    with np.load(table,allow_pickle=False)as orig,np.load(file,allow_pickle=False)as fresh:
        assert set(orig.files)==set(ports['groups'])
        matrix={k:fresh[prefix+k] if k in multi else orig[k] for k in orig.files}
    dest=folder/table.name
    np.savez_compressed(dest,**matrix)
    ports.update(basis_file_hash=sha(dest))
    ports['groups'].update(multi)
    for key,entry in [('foil',foil),('ports',ports),('plane',plane)]:
        save(folder/f'{tag}-{key}.json',entry)


def merge_main(folder):
    with main.mode():
        main.paths.validate()
        paths=read(main.paths.PATHS)
        plane=main.ground.confirm(read(main.ground.PLANE))
        assert paths['prior']==sha(stack.WIDE)
        assert stack.LOCATIONS['wide']==main.grid.SOURCE
        pair=stack.review_ports.NET
        # Only this physical pair uses the separate equal-current adapter in review_ports.
        prior=read(main.grid.SOURCE/'copper.json')['copper']['trial']
        assert pair not in paths['changed']and paths['copper'][pair]==prior[pair]
        update(folder,'main',paths,plane,paths['groups'],paths['matrices']['main-ports'],main.paths.TABLE,'main-ports/')
        return paths,plane


def merge_power(folder):
    additions,original=ref.records()
    ref.join(folder,additions,original)
    paths=power.validate()
    plane=power_ground.confirm(read(power_ground.PLANE))
    per_net=dict(paths['ports'])
    active=per_net.pop('enable')
    update(folder,'power',paths,plane,paths['foil'],per_net,power.TABLE)
    control=folder/'power-enable.json'
    table=folder/'power-enable.npz'
    data=read(control)
    assert sha(table)==data['basis_hash'] and data['geometry_hash']==paths['prior']
    assert active['net']==data['group']['net']=='CTRL_RAW'
    with np.load(power.TABLE,allow_pickle=False)as new:
        np.savez_compressed(table,CTRL_RAW=new['enable'])
    data.update(basis_hash=sha(table),geometry_hash=paths['pcb_hash'],group=active)
    save(control,data)
    return additions,paths,plane


def merge(folder):
    ids=identities()
    main_paths,main_plane=merge_main(folder)
    added,power_paths,power_plane=merge_power(folder)
    plug.stamp()
    plug.adapt(folder)
    shutil.copyfile(plug.A/'reverb-ports.npz',folder/'reverb-ports.npz')
    expected={'power':{**power_paths['foil'],'GND':power_plane['group']},
              'main':{**main_paths['groups'],'GND':main_plane['group']},
              'reverb':read(plug.COPPER)['groups']}
    assert {tag:len(v)for tag,v in expected.items()}==dict(main=34,power=22,reverb=3)
    for tag,key in ids.items():
        assert read(folder/f'{tag}-foil.json')['pcb_hash']==key
    assert len(list(folder.iterdir()))==13
    return added,expected


if __name__=='__main__':
    from tempfile import TemporaryDirectory
    with TemporaryDirectory()as where:
        _,groups=merge(Path(where))
        print('installed_basis.py',sum(len(v)for v in groups.values()),'replaced paths')
