"""Compare two same-size resistor pairs on H copper before native candidate selection."""
from itertools import product
import fixture as f
from fixture import p,h


def run(parts,area,lib):
    rows=[]
    for r in (267,220):
        for state in p.STATES[:4]:
            for scales in product((.999,1.001),(.999,1.001),(.95,1.05)):
                d=f.deck(parts,area,state,(10,r,2.2),factors=scales)
                rows.append(dict(**p.key(state),R220_ohm=r,scales=scales,
                                loops={unit:p.sweep(d,lib,unit,60) for unit in 'AB'}))
        for unit in 'AB':
            field=[v['loops'][unit] for v in rows if v['R220_ohm']==r]
            print(r,unit,min(v['minimum_phase_deg'] for v in field),
                  min(v['minimum_gain_dB'] for v in field),flush=True)
    return dict(files=f.source_files('pairs.py'),revision='T05-H',R219_ohm=10,
                C148_nF=2.2,points_per_decade=60,rows=rows)


if __name__=='__main__':
    print('feedback-response pairs.py',flush=True)
    f.script(run,'pairs')
