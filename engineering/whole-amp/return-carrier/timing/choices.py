"""Hold a single target per source construction. Keep the measured-property requirement explicit."""
from pathlib import Path
import sys,json
from center import E,OUT,sha,read

SELECTION={'drawn':'drawn','lowload':'low','highload':'high'}


def record(filename,key):
    source=E/'offset.json'
    doc=read(source)
    assert doc['source']['centers.json']==sha(OUT) and not doc['release'] and doc['pulse_estimate_only']
    r=doc['groups'][key]['both']
    assert r['worst']['both']['margin_V']>0
    return dict(choice=filename,table_source=sha(OUT),evidence=sha(source),code=sha(Path(__file__)),
        basis=key,increment_pF=r['increment_pF'],offset_pF={'784.0':r['adjust_pF']},
        grade='three',estimated=True,stack_measurement=False,operation_authorized=False,release=False,hardware_verified=False)


if __name__=='__main__':
    assert __debug__
    for name,key in SELECTION.items():
        d=record(name,key)
        f=E/(name+'-banks.json')
        if '--check' not in sys.argv:f.write_text(json.dumps(d,indent=1,allow_nan=False)+'\n')
        assert read(f)==d
        print('choices.py',name,key,d['offset_pF'])
