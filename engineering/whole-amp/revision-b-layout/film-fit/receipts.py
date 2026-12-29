"""Read and write the limited case and current native evidence without loading other adapters."""
import json
from trial import E,BOARD,read
FLAGS=dict(release=False,hardware_verified=False,operation_authorized=False)
INITIAL="ea4a68d0f860b9120bf091bb8b39a08de48378e5756e47faf02322579ad1cf5a"

def baseline():
    receipt=read(E/'project.json')
    assert receipt['readback']['board_hash']==INITIAL==receipt['candidate'][str(BOARD)]
    assert read(E/'identity.json')['candidate']==INITIAL
    return receipt

def receipt(key,result,check,replace=False):
    path=E/(key+'.json')
    body=json.dumps({**result,**FLAGS},sort_keys=True,ensure_ascii=False,indent=2)+'\n'
    if check:assert path.read_text()==body,key
    else:
        assert not path.exists() or replace
        path.write_text(body)

