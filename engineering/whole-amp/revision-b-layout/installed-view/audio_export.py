"""Use the verified wider-feed layout with the installed current and heat exporters."""
from pathlib import Path
from unittest.mock import patch
import sys
from display_set import L,E,HERE,mated,basis,NAMES,read,sha,save
import load_export,map_export,thermal_export
sys.path.insert(0,str(L/'audio-feed'))
from audio_circuit import Layout


def select(model,name):
    assert model.STORE==name=='audio'
    geo=dict(main=mated.main.GEO,power=model.geometry,reverb=mated.GEO)
    files=dict(basis.BOARDS,power=model.POWER)
    ids=model.identities()
    assert all(ids[k]==sha(files[k])==read(geo[k])['pcb_hash']for k in NAMES)
    return model,files,geo


def run(root,output,check):
    model=Layout(root)
    board=root/'board'
    def choose(name):return select(model,name)
    if output=='loads':
        data=load_export.evaluate(board,model)
        data['variant_adapter']=sha(Path(__file__))
        save(E/'audio-loads.json',data,check)
        print('audio_export.py',output,len(data['totals']),data['totals']['102-drive-64']['copper_W80'],flush=True)
        return
    assert read(E/'audio-loads.json')['variant_adapter']==sha(Path(__file__))
    if output=='copper':
        with patch.object(map_export,'select',choose):data=map_export.make(board,'audio')
    else:
        assert output=='heat'
        for f in (board/'audio').glob('case-*.json'):
            assert f.with_suffix('.npz').is_file()
        assert len(list((board/'audio').glob('case-*.json')))==107
        with patch.object(thermal_export,'select',choose):data=thermal_export.export(board,'audio',False)
    data['code']['audio_export.py']=sha(Path(__file__))
    path=E/('audio-'+output+'.js')
    save(path,data,check,'audio'+output.title())
    print('audio_export.py',output,path.stat().st_size,flush=True)


if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]).resolve(),sys.argv[2],'--check'in sys.argv)
