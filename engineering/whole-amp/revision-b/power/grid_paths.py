"""Find open EL34 control-grid paths and bind all six socket-local resistor positions."""
from pathlib import Path
from itertools import product
import csv
import json
import sys

from rating_windows import E,LINES,read,sha
import pulse_windows

R=E.parent
CURRENT=R.parents[1]/'component-selection/current-build/current-parts.csv'
GATE='Bhold_leak 0 bias_grid I=20u*min(1,max(0,-V(bias_grid)))'
STOP='MFR50SFTE52-1K5'
RET='MF0207FTE52-220K'
SOCKET=(('A','V5','R33','JM033','R36','R41','R110',2),
        ('B','V6','R34','JM034','R37','R42','R111',4))


def rows(p):
    with p.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def paths():
    parts={q['ref']:q for q in read(E/'main-packages.json')['parts']}
    control={q['ref']:q for q in read(E/'power-packages.json')['parts']}
    quote={q['mpn']:q for q in rows(E/'one-parts.csv')}
    roles={(q['owner'],q['ref']):q for q in rows(E/'one-uses.csv')}
    loose={q['group']:q for q in rows(E/'one-unresolved.csv')}
    slots=read(E/'wire-map.json')['interfaces']
    assert control['JP027']['pins']=={'1':'BIAS_ADJ','2':'BIAS_OUT','3':'BIAS_STORE'}
    assert control['JP002']['pins']==parts['JM002']['pins']=={'1':'BIAS_OUT'}
    assert control['R440']['pins']=={'1':'BIAS_OUT','2':'GND'} and control['R440']['value']=='2.2M'
    assert slots['P-bias']['labels'][2]=='JP002.1' and slots['M-grid']['labels'][0]=='JM002.1'
    assert quote[STOP]['fit']=='4' and quote[STOP]['code']=='C173144' and quote[RET]['code']=='C513655'
    assert len(quote)==230 and sum(int(v['fit']) for v in quote.values())==673
    assert len(loose)==35 and loose['Cathode protection']['count']=='2'
    old=CURRENT.read_text().splitlines()
    branch={}
    shared=['JP002.1','P-bias 3','bias lead','M-grid 1','JM002.1']
    for leg,tube,ret,pad,stop,screen,shunt,n in SOCKET:
        name='GRID_'+leg+'_FEED'
        assert parts[ret]['pins']=={'1':name,'2':'BIAS_OUT'} and parts[ret]['value']=='220k'
        assert parts[pad]['pins']=={'1':name}
        assert slots['M-grid']['labels'][n-1]==pad+'.1' and slots['M-grid']['contacts'][n-1]==name
        assert slots['M-grid']['far_ends'][n-1]==f'{stop} input. {stop} output goes to {tube} pin 5.'
        assert sum('EL34 sockets,'+stop+',' in s and STOP in s for s in old)==1
        assert roles['Main',ret]['mpn']==RET and roles['Output sockets',stop]['mpn']==STOP
        assert shunt in loose['Cathode protection']['action']
        assert 'HSA501K8J' in loose['Screen and preamp']['action']
        assert all(k not in parts and k not in control for k in (stop,screen,shunt))
        branch[tube]=dict(series=[ret,pad+'.1','M-grid '+str(n),leg+' grid lead',stop,tube+'.5 contact'],
                          screen=screen,shunt=shunt)
    return shared,branch


def failures(common,branch):
    # Open one series connection or remove one complete cable. No DC path through C23 or C24.
    circuit={t:common+q['series'] for t,q in branch.items()}
    names=sorted(set(x for path in circuit.values() for x in path))
    cuts={f:[f] for f in names}
    cuts['P-bias unplugged']=['P-bias 3']
    cuts['M-grid unplugged']=['M-grid 1','M-grid 2','M-grid 4']
    data=[]
    for event,opened in cuts.items():
        unreachable=[t for t,path in circuit.items() if not set(path).isdisjoint(opened)]
        assert unreachable
        data.append(dict(open=event,missing_return=unreachable,JP027_2_still_upstream=True))
    assert len(data)==19 and sum(len(q['missing_return'])==2 for q in data)==7
    return data


def check_deck(net):
    pulse_windows.nodes(net)
    assert net.splitlines().count(GATE)==1
    for k in ('R33 GRID_A_FEED bias_grid 220000.0','R34 GRID_B_FEED bias_grid 220000.0',
              'Rhold bias_grid 0 2.09e+06','Rbranch bias_grid hold_cap 100k','Chold hold_cap 0 8u',
              'RPA OT_PA PA_W 90.52235','RPB OT_PB PB_W 90.52235'):
        assert net.splitlines().count(k)==1,k
    for leg in 'AB':
        for row in (f'Rrelease_{leg} K_{leg} sense_{leg} 100k',f'Clocal_{leg} K_{leg} sense_{leg} 220u',
                    f'Blimit_{leg} K_{leg} sense_{leg} I=min(0.125,max(0,0.125/(1.5+1.25)*V(K_{leg},sense_{leg})))'):
            assert net.splitlines().count(row)==1
    i=net.index('.SUBCKT 6CA7')
    return net[i:net.index('.ENDS',i)]+'.ENDS\n'


def run(folder):
    shared,branch=paths()
    cuts=failures(shared,branch)
    files=[folder/f'warm-{v}.cir' for v in LINES]
    decks=[check_deck(p.read_text()) for p in files]
    assert len(set(decks))==1
    hashes=[Path(__file__),Path(pulse_windows.__file__),CURRENT]+files+[E/n for n in
            ('one-parts.csv','one-uses.csv','one-unresolved.csv','main-packages.json','power-packages.json','wire-map.json')]
    values=[r+s for r,s in product((217800.,222200.),(1485.,1515.))]
    leak=[dict(total_uA=20.,at_pin_uA=i,other_pin_uA=20-i,shift_V=221500*i*1.e-6,
               maximum_shift_V=max(values)*i*1.e-6) for i in (0,1.5,5,10,15,20)]
    return dict(hardware_verified=False,release=False,shared=shared,branch=branch,cuts=cuts,leak=leak,
        grid_return_ohm=[min(values),max(values)],maximum_source_for_500k_ohm=500000-max(values),
        diode_off_path_nominal_ohm=2200000+221500,hashes={f.name:sha(f) for f in hashes},
        scope='Assume intact coupling capacitors for DC continuity. Count functional opens only. The P-bias plug also carries the supply. JP027 can react to that loss but cannot establish the two downstream connections. Do not assume a specified tube or a safe disconnected state.')


if __name__=='__main__':
    x=run(Path(sys.argv[1]))
    (E/'socket-paths.json').write_text(json.dumps(x,allow_nan=False,indent=1)+'\n')
    print(len(x['cuts']),x['grid_return_ohm'],x['leak'][-1])
