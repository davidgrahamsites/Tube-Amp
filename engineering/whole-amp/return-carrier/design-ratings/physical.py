"""Reconcile both sealed development carriers and the separate K position register."""
import csv
import hashlib
import json
from pathlib import Path
from catalog import ROOT

KROOT = ROOT/'return-carrier'
read = lambda p: json.loads(p.read_text())


def board(letter):
    home=KROOT/('revision-'+letter)
    seal=read(home/'evidence/seal.json')
    assert seal['hold'] and not any(seal[k] for k in ('hardware_verified','order','release','operation_authorized'))
    for filename,digest in seal['files'].items():
        assert hashlib.sha256((home/'board'/filename).read_bytes()).hexdigest()==digest,filename
    p=home/'evidence/identity.json'
    assert hashlib.sha256(p.read_bytes()).hexdigest()==seal['evidence'][p.name]
    return read(p)['components']


def compare():
    g,k=board('g'),board('k')
    added=set(k)-set(g)
    assert added=={'R219','R220','C148'} and len(g)==288
    assert [r for r in g if g[r]!=k[r]]==['U1']
    assert g['U1']['pins']['6']=='EQMID'
    g['U1']['pins']['6']='FB'
    assert g['U1']==k['U1']
    for ref,connection in {'R219':['EQMID','FB'],'R220':['FB','COMP'],'C148':['COMP','GND']}.items():
        assert list(k[ref]['pins'].values())==connection
    assert [k[r]['value']for r in ('R219','R220','C148','C33','C34')]==['10','267','2.2n','220n','220n']
    csvfile=ROOT/'revision-b-layout/build-review/evidence/K-only.csv'
    with csvfile.open() as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==len(k)==len({p['ref']for p in rows})
    for x in rows:
        ref=x['ref']
        p=k[ref]
        assert (p['fields']['Trial part'],p['fields']['China code'],p['footprint'],p['value'])==(x['mpn'],x['code'],x['footprint'],x['value'])
        assert x['release']=='0' and p['pad_only']==(not x['mpn'])
    u=k['U2']['pins']
    assert u['4']==u['5']=='GND'
    for pin,out in [(20,21),(24,23),(26,27),(30,29)]:
        pair={u[str(pin)],u[str(out)]}
        assert sum(set(k['C'+str(i)]['pins'].values())==pair for i in range(13,17))==1
    ports={r:p['pins']for r,p in k.items() if r.startswith('J')}
    assert list(ports['J3'].values())==['LO_P','LO_N']
    assert list(ports['J1'].values())==['FX_LV_GAIN_OUT','GND']
    return k,ports
