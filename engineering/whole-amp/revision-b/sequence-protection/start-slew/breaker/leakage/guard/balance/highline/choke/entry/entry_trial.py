"""Build a second charge trial upstream of both existing step contacts."""
import sys
from pathlib import Path
from hashlib import sha256
from unittest.mock import patch
import numpy as np

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent
sys.path.insert(0,str(BASE))
import l1_solve as test
import simulate

def entry(net,when=.406,mode='working',extra=673.2):
    # Use the existing 0.5 ohm contact model. Only the new section is shorted.
    key,=[s for s in net.splitlines() if s.startswith('Rstartup charge main ')]
    assert 'Slead ' not in net and net.count('.model bypass_model SW(')==1
    assert mode in ('working','early','open','weld')
    command=f'PWL(0 0 {when} 0 {round(when+.0001,7)} 1)'
    if mode=='weld':
        command='1'
    if mode=='open':
        command='0'
    if mode=='early':
        command='PWL(0 0 .006 0 .0061 1)'
    add=[key.replace('charge main','charge junction'),f'Rlead junction main {extra}',
         'Vlead initial 0 '+command,'Slead junction main initial 0 bypass_model']
    return net.replace(key,'\n'.join(add))

from step_duty import readings
import json

HERE=ROOT/'evidence'
def record(spec,method=11,closure=.406):
    line=spec[0]
    old=simulate.observe
    base=test.limits
    def observe(get,mode):
        raw=old(get,mode)
        duty=readings(get('time'),get('v(junction)')-get('v(main)'),
                    get('v(charge)')-get('v(main)'),get('v(mid0)')-get('v(main)'),
                    get('i(lch)'),60 if line<150 else 50,
                    (673.2,673.2,178.2),(closure,1.506,3.006))
        return dict(raw,entry=duty)
    with patch.object(test,'limits',lambda net,h:entry(base(net,h),when=closure)), \
         patch.object(simulate,'observe',observe), \
         patch.object(simulate,'SAVE',simulate.SAVE+' v(junction) v(mid0) v(charge)'):
        row=test.solve(*spec,method)
    return row


def verify(rec,spec,closure=.406):
    expected=test.expected
    def circuit(*args):
        return entry(expected(*args),when=closure)
    with patch.object(test,'expected',circuit):
        margin=test.check(rec,spec)
    body=rec['observed']['entry']
    assert max(body['stage_peaks'])==rec['observed']['L1']['peak_A']
    for mark in body['contacts']:
        assert mark['limit_W']==mark['pre_V']*mark['post_A']
    return margin


if __name__=='__main__':
    assert __debug__
    key=sys.argv[1]
    spec=dict(test.models())[key]
    row=record(spec,int(sys.argv[2]))
    path=HERE/(key+'.json')
    text=json.dumps(row,indent=1,allow_nan=False)+'\n'
    if sys.argv[3:]==['--save']:
        path.write_text(text)
    assert path.read_text()==text
    print(key,row['result']['max_A'],verify(row,spec),flush=True)
