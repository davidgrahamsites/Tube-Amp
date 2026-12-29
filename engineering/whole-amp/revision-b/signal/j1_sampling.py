"""Separate frequency sampling from circuit disagreement at J1 and the speaker."""
from pathlib import Path
from hashlib import sha256
import json
import numpy as np
from j1_source import E, FREQ, check, fit, db
import j1_source
import j1_compare
import norton


def terminals(label, grid):
    """Return dB impedance and conductance at log-spaced notes."""
    z = fit.impedance(2j*np.pi*grid, check.MODELS[label])
    return db(grid,z), db(grid,np.real(1/z))/2


def sampling(label, ppd):
    split = np.geomspace(.1, 1e7, 8*ppd+1)
    joined = np.geomspace(20, 2e4, 3*ppd+1)
    z1,g1 = terminals(label, split)
    z2,g2 = terminals(label, joined)
    z0,g0 = terminals(label, FREQ)
    return dict(split_minus_join_Z_dB=(z1-z2).tolist(),join_minus_split_G_dB=(g2-g1).tolist(),
        max_Z_error_dB=float(max(np.max(abs(z1-z0)),np.max(abs(z2-z0)))),
        max_G_error_dB=float(max(np.max(abs(g1-g0)),np.max(abs(g2-g0)))))


def numbers(x):
    return np.asarray(x,dtype=float)


def ratio(j, s, name, scale=20):
    return scale*np.log10(numbers(j[name])/numbers(s[name]))


def main():
    files=[E/'j1-compare.json',E/'j1-power.json']
    full,split=[json.loads(p.read_text()) for p in files]
    assert full['hashes'][files[1].name]==sha256(files[1].read_bytes()).hexdigest()
    assert full['frequency_Hz']==split['frequency_Hz']==FREQ.tolist()
    labels=sorted({x['load'] for x in split['rows']}-{'rated'})
    estimates={l:{n:sampling(l,n) for n in (480,960,1920,3840)} for l in labels}
    rows=[]
    for j in full['rows']:
        q=j['spec']
        key=q['line'],q['tap'],q['coil']
        s,=[x for x in split['rows'] if (x['line'],x['tap'],x['load'])==key]
        assert j['agrees'] and s['step']==q['points']==480
        dv=ratio(j,s,'measured_Vrms')
        di=ratio(j,s,'rms_A')
        dp=ratio(j,s,'mW',10)
        if q['coil']=='rated':
            dz=dg=0.
        else:
            e=estimates[q['coil']][480]
            dz=numbers(e['split_minus_join_Z_dB'])
            dg=numbers(e['join_minus_split_G_dB'])
        i=int(np.argmax(abs(di)))
        residual_i=float(max(abs(di-dv-dz)))
        residual_p=float(max(abs(dp-dv-dg)))
        rows.append(dict(key=key,Hz=float(FREQ[i]),V_dB=float(dv[i]),I_dB=float(di[i]),
            P_dB=float(dp[i]),I_at_max_residual_dB=float((di-dv-dz)[i]),
            max_current_residual_dB=residual_i,max_power_residual_dB=residual_p))
        assert residual_i < .00001 and residual_p < .00001, rows[-1]
    assert len(rows)==42 and len(set(tuple(r['key']) for r in rows))==42
    peak=max(rows,key=lambda x:abs(x['I_dB']))
    more=[Path(m.__file__) for m in (check,fit,j1_source,j1_compare,norton)]+[Path(__file__)]
    receipt=dict(hardware_verified=False,release=False,frequency_Hz=FREQ.tolist(),
        rows=rows,peak=peak,sampling=estimates,hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in files+more},
        scope='Reconstruct only the load terms at each frequency. Keep the original solver outputs, including voltage disagreement. Higher point counts resample the mathematical load alone.')
    print(peak)
    (E/'j1-sampling.json').write_text(json.dumps(receipt,indent=1,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
