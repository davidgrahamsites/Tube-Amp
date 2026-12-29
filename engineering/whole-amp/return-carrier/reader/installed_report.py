"""Compare the installed filter and the initial switching window without mixing time records."""
from pathlib import Path
import sys,hashlib,json,math
D=Path(__file__).resolve().parent.parent
FILE=D/'evidence/installed.json'
FLAGS=dict(release=False,hardware_verified=False,operation_authorized=False)
HASH=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()


def compare():
    docs={}
    def take(board,name):
        path=D/f'revision-{board}/analysis/evidence/{name}.json'
        data=json.loads(path.read_bytes())
        docs[str(path.relative_to(D))]=HASH(path)
        assert all(data[k]==v for k,v in FLAGS.items())
        return data
    search=take('d','settings')
    check=take('d','corners')
    band=search['voltage_band']
    lo,hi=band
    assert search['trials']==5*search['steps_per_grade']==2755 and search['estimated_only']
    assert sum(c['cases']for r in check['results']for c in r['checks'])==check['checked']==6553600
    grades={}
    for entry in search['entries']:
        r=entry['groups']['all']
        assert entry['grades_ppm_K']==[10]*4
        assert len(r['comparisons'])==10
        assert min(q['margin_V']for q in r['comparisons'])==r['margin_V']
        grades[entry['option']]=dict(initial_pct=[a*100 for a in entry['initial']],banks_pF=r['banks_pF'],
            margin_mV=1000*r['margin_V'],window_pF=r['acceptable_pF'],count=r['settings_within'])
    pick={'half-all':search['entries'][3]['groups']['all'],'catalog-drawn':search['entries'][0]['groups']['drawn']}
    boards={}
    for key in 'def':
        main=take(key,'drive')
        for name,h in main['evidence'].items():
            assert HASH(D/f'revision-{key}/analysis/evidence/drive-{name}.json')==h
        assert main['checked_averaged_cycles']==4*703
        assert not main['continuous_switching_validated']
        out=boards[key]={}
        for row in main['comparisons']:
            choice=row['setting']
            side=row['case']
            assert row['banks_pF']==pick[choice]['banks_pF']
            item=f'{choice}-{side}'
            held=take(key,'drive-'+item+'-hold')
            levels=held['data']['levels']
            assert held['data']['checked_cycles']==703 and len(levels)==15
            ids=[q['cycle']for q in levels]
            assert ids==sorted(set(ids))and (ids[0],ids[-1])==(18,720)
            assert all(abs(min(q['peak_V']-lo,hi-q['peak_V'])-q['margin_V'])<1.e-9 for q in levels)
            worst=held['data']['minimum']
            assert worst['margin_V']<=min(q['margin_V']for q in levels)
            assert abs(min(worst['peak_V']-lo,hi-worst['peak_V'])-worst['margin_V'])<1.e-9
            assert worst['cycle']==row['average_worst']and worst['margin_V']*1000==row['average_margin_mV']
            for hz in (376,424):assert (row['khz']==hz)==(side==(1 if hz==376 else 2))
            readings={}
            for label,ns in [('pulse',10)]+([('refined',5)]if item=='half-all-1'else []):
                doc=take(key,'drive-'+item+'-'+label)
                assert doc['step_ns']==ns and doc['signal_hz']==20000 and doc['board']==held['board']==main['board']
                assert doc['fit']['trim_ohm']==row['trim_ohm']==held['fit']['trim_ohm']
                assert doc['pcb']==held['pcb']and len(doc['pcb']['branches_pF'])==21
                assert doc['data']['edge_ns']==4 and doc['data']['khz']==row['khz']
                result=doc['data']['switching']
                data=result['levels_Vpk']
                margins=[min(x-lo,hi-x)for x in data]
                assert len(data)==5 and abs(min(margins)-result['worst_V'])<1.e-9
                assert result['cycle']==14+margins.index(min(margins))
                readings[str(ns)]=dict(cycle=result['cycle'],margin_mV=1000*min(margins),levels_Vpk=data)
            assert math.isclose(readings['10']['margin_mV'],row['switched_margin_mV'],abs_tol=1.e-6)
            out[item]=dict(trim_ohm=row['trim_ohm'],model=row['model'],khz=row['khz'],
                average_margin_mV=1000*worst['margin_V'],average_cycle=worst['cycle'],
                average_cycle18_V=levels[0]['peak_V'],average_cycle720_V=levels[-1]['peak_V'],switching=readings)
        assert set(out)=={'half-all-1','half-all-2','catalog-drawn-1','catalog-drawn-2'}
    return dict(limits_Vpk=band,grades=grades,variants=boards,search_steps=search['trials'],cases=check['checked'],
        reference_checks=check['reference_checks'],max_ppm=max(r['largest_ppm']for r in check['results']),
        selected={name:{k:r[k]for k in ('banks_pF','margin_V','settings_within','acceptable_pF')}for name,r in pick.items()},
        sources=docs,method=HASH(Path(__file__)),**FLAGS)


if __name__=='__main__':
    assert __debug__
    record=compare()
    raw=json.dumps(record,indent=1,allow_nan=False,sort_keys=True)+'\n'
    if '--check'not in sys.argv:FILE.write_text(raw)
    assert FILE.read_text()==raw
    print('installed_report.py',len(record['sources']),'inputs',record['max_ppm'],'ppm',flush=True)
