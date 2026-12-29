"""File boundary. All external project evidence is read only."""
from pathlib import Path
from hashlib import sha256
import json,csv,io

D=Path(__file__).resolve().parent
W=D.parent.parent
E=D/'evidence'
PRE=D.parent/'return-safing'
LINKS={f:PRE/(f+'.html')for f in ['index','parts','fit','logic','feed']}
LINKS.update({k:PRE/'evidence'/v for k,v in [('former','feed-series.csv'),('basis','feed.csv'),
      ('logic_offers','logic_offers.json'),('offers','offers.json'),('limits','limits.json')]})
LINKS.update(catalog=E/'offers.json',mode=W/'simulation/return-mode-current.json',
              budget=D.parent/'evidence/bridge-budget.json')

def checksums():
    return {str(v.relative_to(W)):sha256(v.read_bytes()).hexdigest()for v in LINKS.values()}

def read(name):
    return json.loads(LINKS[name].read_bytes())

def rows(name):
    with LINKS[name].open()as stream:return list(csv.DictReader(stream))

def to_csv(rows):
    text=io.StringIO()
    w=csv.DictWriter(text,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return text.getvalue()

def save(items,check):
    for key,item in items.items():
        path=E/key
        txt=to_csv(item) if key.endswith('.csv')else json.dumps(item,ensure_ascii=False,allow_nan=False,indent=1)+'\n'
        if check:
            assert path.read_text()==txt,key
        else:
            path.write_text(txt)
