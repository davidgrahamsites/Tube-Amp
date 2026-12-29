"""Bind the warm bias nodes to physical pickup contacts and reject a swapped or reused name."""
from pathlib import Path
from hashlib import sha256
from itertools import permutations
import csv
import json
import sys

R=Path(__file__).resolve().parents[1]
E=R/'evidence'
LINES=(108,120,132,198,220,235.4,242)
PICKUPS=[
    ('JP027.1','BIAS_ADJ','bias_out','Main source','R38.2 RV10.1 D440.2 D440.3'),
    ('JP027.2','BIAS_OUT','bias_grid','Protected grid bus','D440.1 D441.1 R440.1 R441.1 JP002.1'),
    ('JP027.3','BIAS_STORE','hold_cap','Reserve','R441.2 C440.2'),
    ('JP026.1','BIAS_START','p440','Independent source','D442.2 D442.3'),
    ('JP026.2','GND','0','Start return','C440.1 R440.2')]
BRIDGE=('D441.2','D441.3','D442.1')
GRID=('JM002.1','R33.2','R34.2')
SITES={'JP002.1':('P-bias',3),'JM002.1':('M-grid',1)}
FILES=('power-schematic','power-packages','main-packages','wire-map','bias-quiet','reserve')
SHEETS=('05_bias.kicad_sch','06_reserve.kicad_sch')


def read(name):
    return json.loads((E/(name+'.json')).read_text())


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def drawings():
    schematic=read('power-schematic')
    assert schematic['observed']['erc']==0 and schematic['observed']['pins']==516
    for sheet in SHEETS:
        assert digest(R/'cad'/'power'/sheet)==schematic['files'][sheet]
    parts={}
    for name in ('power','main'):
        parts[name]={r['ref']:r for r in read(name+'-packages')['parts']}
    def pin(key,board='power'):
        ref,p=key.split('.')
        return parts[board][ref]['pins'][p]
    wire=read('wire-map')['interfaces']
    contact={r['Drawing contact']:r for r in csv.DictReader((E/'wire-check.csv').open(encoding='utf-8-sig'))
             if r['Drawing contact']}
    result=[]
    for label,net,old,role,refs in PICKUPS:
        group,t=label.split('.')
        links=refs.split()
        for key in [label]+links:assert pin(key)==net,(key,net)
        assert wire[group]['contacts'][int(t)-1]==net and wire[group]['labels'][int(t)-1]==label
        assert contact[label]['Net']==net and int(contact[label]['Slot'])==int(t)
        result.append(dict(label=label,drawing=net,model=old,role=role,also=links))
    assert {pin(k) for k in BRIDGE}=={'BIAS_DUAL'}
    assert {pin(k,'main') for k in GRID}=={'BIAS_OUT'}
    for label,(group,slot) in SITES.items():
        assert contact[label]['Study only']==group and int(contact[label]['Slot'])==slot
        assert contact[label]['Net']=='BIAS_OUT' and wire[group]['labels'][slot-1]==label
        assert wire[group]['contacts'][slot-1]=='BIAS_OUT'
    order=wire['JP027']['contacts']
    rejected=[p for p in permutations(order) if any(pin('JP027.'+str(k+1))!=n for k,n in enumerate(p))]
    assert len(rejected)==5
    assert parts['power']['R440']['mpn']=='HVR3700002204FR500'
    assert parts['power']['R440']['value']=='2.2M' and parts['power']['R441']['value']=='100k'
    return result,rejected


def deck(file):
    cards={}
    names={'R38','Rtrim','Rhold','Dhold','D440a','D440b','Rbranch','Chold','R33','R34',
           'Rproofup','Rproofgrid','Rproofcap','R440start'}
    for line in file.read_text().splitlines():
        if not line or line.split(' ',1)[0] not in names:continue
        a=line.split()
        assert a[0] not in cards
        cards[a[0]]=a[1:]
    assert set(cards)==names
    assert cards['R38'][:2]==['bias_filter','bias_out'] and cards['Rtrim'][0]=='bias_out'
    assert cards['Rhold'][:2]==['bias_grid','0'] and float(cards['Rhold'][2])==2.09e6
    assert cards['Dhold'][:2]==['bias_grid','bias_out']
    assert cards['D440a'][:2]==['bias_grid','d440'] and cards['D440b'][:2]==['d440','p440']
    assert cards['Rbranch']==['bias_grid','hold_cap','100k'] and cards['Chold']==['hold_cap','0','8u']
    assert cards['R33'][:2]==['GRID_A_FEED','bias_grid'] and cards['R34'][:2]==['GRID_B_FEED','bias_grid']
    for k,item in zip(('Rproofup','Rproofgrid','Rproofcap','R440start'),PICKUPS[:4],strict=True):
        assert cards[k][:2]==[item[2],'proof_ref']
    return cards


def loss():
    rows=[]
    for q in read('bias-quiet')['nominal']:
        x=q['trip']
        if 'observed_native_at_command_V' not in x:continue
        assert q['case']['fault']=='R40 open' and x['old_capture_would_miss']
        source=x['observed_native_at_command_V']
        grid=x['observed_grid_at_command_V']
        assert grid<-30.05 and source>=-29.95
        rows.append(dict(line_V=q['case']['line'],time_s=max(x['commands_s'].values()),
            JP027_1_V=source,JP027_2_V=grid,wrong_pickup_would_miss=True))
    assert sorted(q['line_V'] for q in rows)==[235.4,242]
    quiet=[r for r in read('reserve')['rows'] if r['fault']=='main bias missing']
    assert len(quiet)==2 and all(not r['play_allowed'] and r['timing_s']['main_ready'] is None for r in quiet)
    return rows


def resistor():
    # Use linear sums as explicit stress examples. Manufacturer tests are separate.
    nominal=2.2e6
    cases=[]
    for name,tol,solder,aging,delta in [
            ('raw part and solder allowance',.01,.01,.015,80),
            ('screened after assembly',.005,0,.015,130),
            ('screened with two accumulated exposures',.005,0,.030,130)]:
        lower=nominal*(1.-tol-solder-aging-.0002*delta)
        cases.append(dict(name=name,start=tol,solder=solder,exposure=aging,temperature_change_K=delta,
            minimum_ohm=lower,above_model=lower>=2.09e6))
    assert [r['above_model'] for r in cases]==[False,True,False]
    return dict(nominal_ohm=nominal,modeled_ohm=2.09e6,checks=cases,
        R25_min_ohm=nominal*.995,R25_max_ohm=nominal*1.005,
        limits='Use 25 C as the comparison temperature. Account for uncertainty inside the installed interval. These linear combinations of separate test allowances illustrate sensitivity only. There is no warranty for combined exposure or upper discharge time.')


def run(folder):
    rows,invalid=drawings()
    decks=[deck(folder/f'warm-{v}.cir') for v in LINES]
    assert all(d==decks[0] for d in decks)
    paths=[Path(__file__),R/'power'/'warm_net.py',R/'power'/'latency.py',E/'wire-check.csv']
    paths.extend(E/(k+'.json') for k in FILES)
    out=dict(hardware_verified=False,release=False,hashes={p.name:digest(p) for p in paths},
        pickup=rows,wrong_orders=invalid,harness=SITES,grid_ends=GRID,intermediate=BRIDGE,
        lines_V=LINES,common_warm_cards=decks[0],example=loss(),R440=resistor(),
        scope='Compare revision B schematic and proposed contacts against the legacy warm model and the recorded slow loss of main bias. Distinct wire labels, contact order and model names are intentional. Never infer actual continuity or authorization from this file.')
    (E/'bias-pickups.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print(len(decks),'warm decks,',len(invalid),'rejected orders',out['example'],out['R440']['checks'])


if __name__=='__main__':run(Path(sys.argv[1]))
