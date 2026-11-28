"""CB-023. Exercise the lower-capacitance charger and a band-limited gate command."""
from contextlib import contextmanager
from itertools import product
import json
import multiprocessing
import sys
from unittest.mock import patch

import fixed_gain as gain
import live_bias_short
import qualify_dual_bridge
from vendor_bridge import DIODE_SHA, vendor_pair
from sic_shunt import MODEL_SHA


@contextmanager
def receiver(diode, cap, barrier, *args, **settings):
    original = gain._load

    def insert(deck):
        lines = deck.splitlines()
        for suffix in ('', 'B20'):
            node = 'cmd13'+suffix
            island = 'island13'+suffix
            drive = 'shaped23'+suffix
            # Filter the command before its low-impedance buffer. The buffer still drives the gate.
            i = next(i for i,l in enumerate(lines) if l.startswith('Rgate13'+suffix+' '))
            lines[i] = lines[i].replace(' '+node+' ', ' '+drive+' ')
            lines[lines.index('.end'):lines.index('.end')] = [
                f'Rcmd23{suffix} {node} pole23{suffix} 100',
                f'Ccmd23{suffix} pole23{suffix} {island} 47p',
                f'Ebuf23{suffix} {drive} {island} pole23{suffix} {island} 1']
            for name in ('RSH', 'Rtail13'):
                for i,line in enumerate(lines):
                    if line.startswith(name+suffix+' '):
                        fields=line.split()
                        # Retain the fixture's extra resistance. Substitute 0.47 for the 2.2 ohm return component.
                        fields[-1]=str(float(fields[-1])-2.2+.47)
                        if float(fields[-1])<=0:
                            raise ValueError(line)
                        lines[i]=' '.join(fields)
        original('\n'.join(lines))

    with patch.object(gain,'_load',insert),vendor_pair(diode,cap,barrier,*args,**settings):
        yield


def check(spec):
    sic,diode,kind,cap,barrier,args=spec
    module = live_bias_short if kind=='charged' else qualify_dual_bridge
    with patch.object(module,'dual_bridge',lambda *a,**kw:receiver(diode,cap,barrier,*a,**kw)):
        row=module.case((sic,*args))
    for k in ('Cjo_pF','transit_ns','ratio'):
        row.pop(k,None)
    return dict(row,fixture=kind,terminal_pF=cap,charger_pF=barrier)


def cases(sic,diode):
    for cap,barrier in product((390,470),((1.5,10),(10,1.5),(10,10))):
        for a,b in ((2,2),(0,2),(2,0)):
            for v in (-160,160):
                yield sic,diode,'quiet',cap,barrier,('quiet',v,None,a,b,None,0,False)
    for cap,v,hot in product((390,470),(.135,4.27,13.5,22,42.7,85,135),(False,True)):
        yield sic,diode,'audio',cap,(10,10),('tone',v,hot,2,2,None,0,False)
    for a,b,late in ((0,1.5,'B'),(1.5,0,'A'),(0,1.8,'B'),(1.8,0,'A')):
        for phase,sign in product((0,90,180,270),(-1,1)):
            yield sic,diode,'playing',390,(10,10),('playing',phase,sign,a,b,late,20,False)
    for ch,sign,k in product('AB',(-1,1),(-.25,.25)):
        yield sic,diode,'charged',390,(10,10),(ch,'quiet',sign,None,30,k,1)
    for ch,sign,phase in product('AB',(-1,1),(90,270)):
        yield sic,diode,'charged',390,(10,10),(ch,'playing',sign,phase,30,-.25,1)


if __name__ == '__main__':
    with multiprocessing.get_context('spawn').Pool(5,maxtasksperchild=1) as pool:
        rows=pool.map(check,cases(*sys.argv[1:3]),chunksize=1)
    (gain.MODULE/'results/low-cap-charger.json').write_text(json.dumps(dict(
        diode_sha256=DIODE_SHA,sic_sha256=MODEL_SHA,rows=rows),indent=1,default=float)+'\n')
