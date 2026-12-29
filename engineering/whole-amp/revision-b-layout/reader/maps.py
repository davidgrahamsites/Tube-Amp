"""Pack numerical samples for file:// viewing. Keep the raw, integrated totals in bridge.json."""
from pathlib import Path
import sys
import io
import base64
import json
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'capture'))
from paths import E,read,pcb,sha


def pack(row):
    j,p,mask,pad=row
    rgb=np.zeros((*j.shape,3),dtype='uint8')
    # Square-root companding. 1 and 2 identify copper and a terminal. No alpha rescaling.
    rgb[:,:,0]=np.rint(255*np.sqrt(np.clip(j/40,0,1)))
    rgb[:,:,1]=np.rint(255*np.sqrt(np.clip(p/1.6,0,1)))
    rgb[:,:,2]=np.where(pad,2,np.where(mask,1,0))
    assert np.max(j)<40 and np.max(p)<1.6
    data=io.BytesIO()
    Image.fromarray(rgb).save(data,format='PNG')
    return base64.b64encode(data.getvalue()).decode()


def make(folder):
    v=read(E/'bridge.json')
    assert v['pcb_sha256']==sha(pcb('power'))
    for key,rows in v['results'].items():
        for name,n in rows.items():
            with np.load(folder/(key+'-'+name+'.npz')) as grid:
                n['grid']=grid['grid'].tolist()
                for item in n['layers']:
                    item['data']=pack(grid[item['layer']])
    f=E/'map-data.js'
    f.write_text('window.bridgeData='+json.dumps(v,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n')
    print('maps.py',f.stat().st_size,len(v['pads']),'pins')


if __name__=='__main__':
    make(Path(sys.argv[1]))
