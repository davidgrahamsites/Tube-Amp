"""Replay the added precharge and mixer coils on the existing U4 low-line supply."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import re

from check_u4_bus_start import build
from check_u4_foldback import HERE, MODEL_HASHES, VENDOR, solve_deck


def run(job):
    mode,temp,extra = job
    deck,_=build((mode,16.17763659047084,120,11.4,.1,.5,temp),VENDOR)
    deck=deck.replace('Bshort faultload 0 I=V(faultload)*(1e-12+10*V(ctl))','Roff faultload 0 1T')
    assert 'Bshort faultload' not in deck
    deck=re.sub(r'^\.meas tran .*\n','',deck,flags=re.M)
    extra_net=''
    if extra:
        for n,(ohm,when) in enumerate(((150,.050),(150,.080),(500,.110))):
            extra_net+=(f'Vcmd{n} cmd{n} 0 PWL(0 0 {when} 0 {when+.0001} 1)\n'
                        f'Bcoil{n} bus 0 I=V(cmd{n})*V(bus)/{ohm}\n')
    probes={}
    for label,at in (('before',.045),('first',.075),('final',.105),('unmuted',.135)):
        for node in ('bus','inp','u5in'):
            probes[node+'_'+label]=f'FIND V({node}) AT={at}'
    statement=''.join(f'.meas tran {k} {v}\n' for k,v in probes.items())
    deck=deck.replace('\n.end\n','\n'+extra_net+statement+'.end\n')
    assert '.meas tran bus_unmuted' in deck
    return solve_deck(deck,probes,'/Applications/LTspice.app/Contents/MacOS/LTspice',
                      dict(mode=mode,temp_C=temp,extra_coils=extra,deck_sha256=sha256(deck.encode()).hexdigest()))


if __name__=='__main__':
    assert all(sha256((VENDOR/k).read_bytes()).hexdigest()==v for k,v in MODEL_HASHES.items())
    jobs=[(mode,t,extra) for mode in ('original','linear') for t in (25,98) for extra in (False,True)]
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows=list(pool.map(run,jobs))
    (HERE.parent/'results/start-contact-load.json').write_text(json.dumps(dict(checkpoint='CB-277',
        source_V=16.17763659047084,coil_ohm=[150,150,500],coil_timing_s=[.050,.080,.110],
        model_sha256=MODEL_HASHES,rows=rows,hardware_verified=False),indent=1)+'\n')
