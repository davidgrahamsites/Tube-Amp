"""Compare reed and optical shunt capacitance in the dry and spring signal paths."""
import argparse
from pathlib import Path
import json
import math
from unittest.mock import patch

from check_limiter_transfer import amp,network,DIVIDERS,BAV199_SHA,vendor_model,transfer


def sweep(sic,diode,bav):
    original=transfer.netlist
    model=vendor_model(Path(bav),BAV199_SHA,'DI_BAV199')
    results=[]
    for source in ('pedal','tank'):
        baseline=None
        for contact,ohms,pf in [('reference',None,0),('reed_2pF',1e10,2),('harness_10pF',1e10,10),
                                ('optical_500pF',1e10,500),('tripped_reed',.2,2)]:
            def build(*args):
                deck=network(original(*args),model,*DIVIDERS['light'])
                if ohms is None:
                    return deck
                return deck.replace('.end\n',f'Rshunt MIX_OUT 0 {ohms}\nCstray MIX_OUT 0 {pf}p\n.end\n')
            with patch.object(transfer,'netlist',build):
                rows=transfer.sweep(sic,diode,'active',source,frequencies=(20,82,440,1000,5000,10000,20000))
            if baseline is None:
                baseline=rows
            for base,row in zip(baseline,rows,strict=True):
                assert row['hz']==base['hz']
                ratio=complex(*row['responses']['speaker'])/complex(*base['responses']['speaker'])
                results.append(dict(source=source,contact=contact,hz=row['hz'],speaker_change_dB=20*math.log10(abs(ratio)),
                                    speaker_per_V=row['responses']['speaker']))
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ('sic','diode','bav'):
        parser.add_argument(n)
    args=parser.parse_args()
    (amp.AMP/'simulation/mute-contact-transfer.json').write_text(json.dumps(dict(checkpoint='CB-257',
        rows=sweep(args.sic,args.diode,args.bav),hardware_verified=False),indent=1)+'\n')
