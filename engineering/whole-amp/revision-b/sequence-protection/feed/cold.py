"""Replay the same four 132 V cold fixtures with the two revised gate feeds."""
from pathlib import Path
from unittest.mock import patch
import sys
from feed_fixture import c,stamp
import first_ms as cold

def run(root,label,preview,verify):
    path=f'start-{label}.json'
    feed_cards=tuple((head+' 74850.0',head+' 99000')for head in c.CARDS)
    with patch.object(cold,'LINES',cold.LINES+feed_cards):
        if preview:
            info=cold.transient(root,label,True)
            print('cold.py preview',label,info['candidate'][:10])
            return
        old=c.ph.read(c.divider.STORE/path)
        inputs=stamp(__file__,cold.__file__,c.divider.STORE/path)
        if verify:data=c.ph.read(c.STORE/path)
        else:
            data=cold.transient(root,label,False)
            data.update(inputs)
        cold.verify(root,label,data)
    assert all(data[k]==v for k,v in inputs.items())
    assert old['original']==data['original'] and old['candidate']!=data['candidate']
    c.write(path,data,verify)

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Enable assertions')
    for label in ('abrupt','ramp','late','absent'):
        run(Path(sys.argv[1]),label,'--preview'in sys.argv,'--check'in sys.argv)
