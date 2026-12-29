"""Assemble the offline selector from the reviewed record without recalculating the stress table."""
from pathlib import Path
import json
import sys
from hashlib import sha256

ROOT=Path(__file__).resolve().parent.parent
SOURCE=ROOT/'evidence/load-bank.json'
OUT=ROOT/'evidence/load-bank.js'


def data():
    payload=json.loads(SOURCE.read_text())
    assert payload['order']==0 and not payload['operation_authorized']
    assert len(payload['comparisons'])==36
    payload['source_sha256']=sha256(SOURCE.read_bytes()).hexdigest()
    return 'window.speakerFixture='+json.dumps(payload,separators=(',',':'),ensure_ascii=False,allow_nan=False)+';\n'


if __name__=='__main__':
    s=data()
    if '--check'in sys.argv:assert OUT.read_text()==s
    else:OUT.write_text(s)
    print('load-bank/expose.py',len(s))
