"""CB-051. Individually vary the receiver passives in the actual AC and fault decks."""
from itertools import product
import json
import multiprocessing
import re
import sys
from unittest.mock import patch

from charge_ready import gain
from loaded_audio_band import run

CAPS=(560,150,82,680)
COILS=(.0047,.010)


def component(deck,name,value):
    deck,count=re.subn(rf'(?im)^({name} \S+ \S+) [^\s]+$',lambda m:f'{m[1]} {value}',deck)
    assert count==1,name
    return deck


def configure(deck,windings,cap_signs,feedback_signs=None,cap_error=.013,arm_error=.001):
    for name,inductance,sign in zip(('L8a','L8b'),COILS,windings):
        deck=component(deck,name,inductance*(1+sign*.1))
    for name,cap,sign in zip(('CENTRY8','CMID8','CLOCAL8','Cterminal18'),CAPS,cap_signs):
        deck=component(deck,name,f'{cap*(1+sign*cap_error)}p')
    if feedback_signs is not None:
        first,second=feedback_signs
        for name,value,sign in [('RLOW2',39100,first),('RLOW1',10000,-first),('RF1',24000,second),
                                ('RF2',24000,second),('RG',2000,-second)]:
            deck=component(deck,name,value*(1+sign*arm_error))
    return deck


def band(job):
    sic,diode,harness,contact,hot,windings,caps,ratios,isolation,bias=job
    original=gain._load
    def load(deck):
        # Harness and contact normally move together in the named fixtures.
        # Replace their physical elements after the original factory completes.
        deck=component(deck,'CHAR6',f'{max(harness,.001)}p')
        for name in ('CNC1','CNC2'):
            deck=component(deck,name,f'{contact}p')
        original(configure(deck,windings,caps,ratios))
    with patch.object(gain,'_load',load):
        row=run((sic,diode,isolation,680,4559 if hot else 4841,hot,1.,bias))
    return dict(harness_pF=harness,contact_pF=contact,temp_C=85 if hot else 25,L=windings,
                C=caps,divider=ratios,isolation_pF=isolation,bias_V=bias,
                low_dB=row['band_including_edges_dB'][0],high_dB=row['band_including_edges_dB'][1],
                gain20k_dB=row['gain_dB']['20000'])


if __name__=='__main__':
    # Both feedback ratios and each of the four capacitors take independent signs.
    # Barrier and bias are set to the named worst endpoint for each temperature.
    signs=(-1,1)
    jobs=((sys.argv[1],sys.argv[2],h,o,hot,windings,caps,ratios,(.1,.1) if hot else (20,20),2.16 if hot else 2.04)
          for h,o,hot,windings,caps,ratios in product((0,500),(30,150),(False,True),
                product(signs,repeat=2),product(signs,repeat=4),product(signs,repeat=2)))
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=24) as pool:
        rows=pool.map(band,jobs,chunksize=4)
    dest=gain.MODULE/'results/receiver-tolerances.json'
    dest.write_text(json.dumps(dict(rows=rows),separators=(',',':'))+'\n')
