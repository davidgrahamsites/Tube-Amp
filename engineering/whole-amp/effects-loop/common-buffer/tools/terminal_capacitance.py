"""CB-046. Screen the terminal capacitor with the winding damper removed."""
import json
import multiprocessing
import sys
from regulated_island import cases,run
from charge_ready import gain


def trials(sic,diode):
    for caps,spec in cases(sic,diode):
        if caps!=(20,20):
            continue
        kind,t,data=spec[2],spec[3],spec[-1]
        audio=kind=='audio' and data[1]==42.7
        finite=kind=='finite' and t==-25 and data==(-1,90)
        short=kind=='charged' and data[0]=='B' and data[2]==-1 and data[-2]==.25
        burst=kind=='burst' and data[2:]==(0,2.16)
        if not (audio or finite or short or burst):
            continue
        for nominal in (620,680,750,820):
            cap=nominal*spec[4]/560
            yield ((caps,(*spec[:4],cap,*spec[5:])),nominal)


def trial(job):
    circuit,nominal=job
    return dict(run(circuit),nominal_terminal_pF=nominal)


if __name__=='__main__':
    jobs=trials(*sys.argv[1:3])
    output='terminal-capacitance'
    if '--qualify' in sys.argv:
        output='terminal-capacitance-loaded'
        jobs=(((caps,(*spec[:4],680*spec[4]/560,*spec[5:])),680)
              for caps,spec in cases(*sys.argv[1:3]))
    with multiprocessing.get_context('spawn').Pool(8,maxtasksperchild=1) as pool:
        rows=pool.map(trial,jobs,chunksize=1)
    (gain.MODULE/'results'/f'{output}.json').write_text(json.dumps(dict(rows=rows),indent=1,default=float)+'\n')
