"""Compare the isolated circuit change. Hold every shared input assumption equal on G and H."""
import json
import probe as p
from probe import h,ti,np


def run(parts,area,old,lib):
    raw=h.g.board()
    path=h.g.G/'reader/evidence/copper.js'
    pcb=json.loads(path.read_text().split('=',1)[1].strip().rstrip(';'))
    assert pcb['hash']==h.digest(h.g.G/'board/T05_Return.kicad_pcb')
    actual=json.loads((h.E/'copper.js').read_text().split('=',1)[1].strip().rstrip(';'))
    for n in h.NETS:
        if n not in ('FB','COMP','EQMID'):
            for key in ['tracks','vias']:
                assert sorted(row for row in pcb[key] if row[0]==n)==sorted(
                       row for row in actual[key] if row[0]==n),n
            old_lands=[(r,pad) for r,row in pcb['parts'].items() for pad in row['pads']
                       if row['pins'].get(pad[0])==n]
            new_lands=[(r,pad) for r,row in actual['parts'].items() for pad in row['pads']
                       if row['pins'].get(pad[0])==n]
            assert sorted(old_lands)==sorted(new_lands),n
    pf={n:d['area_pF'] for n,d in area.items() if n not in ('FB','COMP')}
    pf['EQMID']=h.g.shunts(raw)['EQMID']
    rows=[]
    for state in p.STATES:
        va,vp,heavy,source=state
        base=h.g.fixture(raw,pf,va,vp,source,heavy)
        base=[s.replace('C6 SUM_LP EQ_OUT 20p','C6 SUM_LP EQ_OUT 18p')
               .replace('C9 LP_IN EQMID 48p','C9 LP_IN EQMID 47p') for s in base]
        assert 'C6 SUM_LP EQ_OUT 18p' in base and 'C9 LP_IN EQMID 47p' in base
        g=h.g.trial(base,vp,'G',heavy)
        trial=h.g.trial(base,vp,'feedback',heavy)
        hdeck=h.fixture(parts,area,state)
        f,z,_=p.transfer(hdeck,lib)
        fg,gain_g=ti.audio(g,lib)
        ft,gain_t=ti.audio(trial,lib)
        assert np.array_equal(f,fg) and np.array_equal(f,ft)
        loop={}
        for unit in 'AB':
            fs,r,_,_=ti.sweep(g,lib,unit)
            loop[unit]=h.analysis.metrics(fs,r)
        rows.append(dict(**p.key(state),G=loop,H_vs_G=p.compare(f,z,gain_g),
                         H_vs_trial=p.compare(f,z,gain_t)))
    files=h.sources('matched.py')
    files[str(path.relative_to(h.g.WHOLE))]=h.digest(path)
    return dict(files=files,common_pF=pf,rows=rows,C6_pF=18,C9_pF=47)


if __name__=='__main__':
    print('feedback-recheck matched.py',flush=True)
    p.script(run,'matched.json')

