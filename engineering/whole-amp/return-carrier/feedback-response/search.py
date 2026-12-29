"""Screen candidate ratios and one-component options at the prior limiting H load."""
import fixture as f

CASES=[(499,499,2.2,0),(10,267,2.2,0),(10,220,2.2,0),(10,249,2.2,0),(10,330,2.2,0),
       (10,200,2.2,0),(10,300,2.2,0),(10,220,2.2,47),(10,267,2.2,47),
       (10,499,2.2,0),(10,499,2.2,47),(10,499,2.2,100),(10,499,2.2,220),
       (10,499,2.2,470),(10,499,2.2,1000),(499,750,2.2,0),(499,1000,2.2,0),(499,1500,2.2,0),
       (249,499,2.2,0),(100,330,2.2,0),(499,499,1,0),(499,499,.47,0),
       (10,220,1,0),(10,267,1,0),(100,499,2.2,100),(100,499,2.2,220),
       (100,499,2.2,470),(100,499,2.2,1000)]


def run(parts,area,lib):
    state=f.p.STATES[3]
    result=[]
    for i,case in enumerate(CASES):
        d=f.deck(parts,area,state,case[:3],bypass=case[3])
        a,b=[f.p.sweep(d,lib,unit) for unit in 'AB']
        row=dict(values=case,array_A=a,array_B=b)
        if b['passed'] and i<16:
            for signal in ['B','bias']:
                row[signal]=f.pulse(d,lib,signal,80)
        result.append(row)
        print(case,round(a['minimum_phase_deg'],2),round(b['minimum_phase_deg'],2),
              round(b['minimum_gain_dB'],2),
              [[round(row[k][nm],4) for nm in ['peak_mV','settle_us','pin7_max_uA','pin7_max_change_uA']]
                for k in ['B','bias'] if k in row],flush=True)
    return dict(files=f.source_files('search.py'),base='T05-H',state=f.p.key(state),
                names=['R219_ohm','R220_ohm','C148_nF','BIAS5_extra_pF'],max_step_ns=80,rows=result)


if __name__=='__main__':
    print('feedback-response search.py',flush=True)
    f.script(run,'search')

