"""CB-064. Exercise mixed windings, mismatched barriers and real winding terminal stress."""
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

from winding_event_check import run as event
from winding_centering import original,receiver,specification
from four_resistor_receiver import LIMITS
import four_resistor_receiver as four
from regulated_island import cases
from filter_faults import trial


def band(job):
    args,pair,parts,resistance=job
    spec=specification(pair)
    with patch.object(original,'SPEC',spec),patch.object(receiver,'COILS',tuple(c['L'] for c in spec['coils'])), \
         patch.object(four,'CAPS',(*parts[:3],680)),patch.object(four,'FEEDBACK',parts[3]):
        return dict(four.band((args,resistance)),winding_codes=pair,filter_parts=parts)


def pulse(job):
    barriers,spec,pair,parts,r,sign=job
    original_load=receiver.gain._load
    def load(deck):
        original_load(receiver.component(deck,'RISO',r))
    receiver.gain.pulse_winding.STATE['seen']=None
    with patch.object(original,'SPEC',specification(pair)),patch.object(receiver.gain,'_load',load):
        row=trial(((barriers,spec),parts,sign))
    readings=receiver.gain.pulse_winding.STATE['seen']
    if row['completed']:
        assert readings and len(readings)==2
    return dict(row,winding_codes=pair,coil_peaks=readings,RISO_ohm=r)


if __name__=='__main__':
    sic,diode=sys.argv[1:3]
    pair=('395','825')
    parts=(470,82,120,38250)
    probes=[]
    for h,c,hot,rsign,l,cap,barrier in product((0,500),(30,150),(False,True),(-1,1),
                product((-1,1),repeat=2),((-1,-1,-1,-1),(-1,-1,1,1),(1,1,1,1)),((.1,.1),(20,20),(.1,20),(20,.1))):
        args=(sic,diode,h,c,hot,l,cap,(rsign,rsign),barrier,2.16 if hot else 2.04)
        probes.append((args,pair,parts,LIMITS[0 if rsign==1 else 1]))
    switches=[]
    for barriers,spec in cases(sic,diode):
        t,data=spec[3],spec[-1]
        if spec[2]!='finite' or barriers!=(20,20):
            continue
        for sign in (-1,1):
            adjusted=(*spec[:4],680*(1+sign*.013),*spec[5:])
            switches.append((barriers,adjusted,pair,parts,LIMITS[0],sign))
    quiet=[]
    for barriers,spec in cases(sic,diode):
        if barriers!=(20,20) or spec[2]!='charged':
            continue
        for sign in (-1,1):
            adjusted=(*spec[:4],680*(1+sign*.013),*spec[5:])
            quiet.append(((barriers,adjusted),pair,parts,sign,LIMITS[0]))
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=12) as pool:
        transients=pool.map(pulse,switches,chunksize=1)
        quiet_rows=pool.map(event,quiet,chunksize=1)
        steady=pool.map(band,probes,chunksize=3)
    dest=receiver.gain.MODULE/'results'/('winding-witness-'+pair[0]+'-'+pair[1]+'.json')
    dest.write_text(json.dumps(dict(pulses=transients,quiet=quiet_rows,band=steady),separators=(',',':'),default=float)+'\n')
