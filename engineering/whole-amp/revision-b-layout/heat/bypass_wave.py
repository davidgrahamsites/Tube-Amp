"""Measure the raw auxiliary voltage at the bank terminals for a separate bypass-current sensitivity."""
import sys
import numpy as np
from pathlib import Path
from unittest.mock import patch
import rectifiers as r
from rectifiers import aux,sha,read,SP,E

CASES=(272,325,102,453)
ORIGINAL=r.extract


def capture(q,output):
    result=ORIGINAL(q)
    t=np.array(SP.vector('time'))
    i=int(np.searchsorted(t,5.8))-1
    assert i>=0 and t[-1]>=6.-1.e-9
    output['t']=t[i:]
    for k,rail in (('vpos','rawp'),('vneg','rawn')):
        output[k]=np.array(SP.vector('v('+rail+')'))[i:]
    return result


def name(folder,i):
    return folder/f'raw-aux-{i}.npz'


def run(folder):
    rows=read(aux.SOURCE)['rows']
    hashes={f.name:sha(f) for f in aux.INPUTS}
    assert all(hashes.get(k)==v for k,v in read(aux.SOURCE)['hashes'].items())
    base=aux.TRIAL.trial_manifest()
    with patch.object(aux.TRIAL,'trial_manifest',lambda:base):
        for i in CASES:
            row=rows[i]
            output={}
            def observe(q):return capture(q,output)
            target=name(folder,i)
            with patch.object(r,'extract',observe):
                result=r.play(row)
            assert result['model_hash']==row['digest']
            if (E/'loss-rectifier.json').is_file():
                prior=read(E/'loss-rectifier.json')['rows'][i]
            else:
                prior=read(folder/'thermal-rectifier'/(row['digest'][:24]+'.json'))['result']
            assert prior['model_hash']==result['model_hash']
            assert abs(prior['winding_rms_A']-result['winding_rms_A'])<1.e-5
            np.savez_compressed(target,**output,source=sha(aux.SOURCE),model=row['digest'],reader=sha(Path(__file__)))
            print('bypass_wave.py',i,row['line_V'],len(output['t']),np.ptp(output['vpos']),np.ptp(output['vneg']),flush=True)


if __name__=='__main__':run(Path(sys.argv[1]))
