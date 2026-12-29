"""Build a B1 high-voltage transient with both auxiliary windings on the same core."""
import sys
import math
from board import CACHE, REV
sys.path.insert(0,str(REV/'power'))
import models as m
import trench_start
from check_main_winding_supply import rectifier_deck

LINES=(132,235.4,242)
STOP=10.8
LOSS=8.5
OFF=9.4
RETURN=9.6
BLOCK=10.3
RETRY=10.5

def source(v,cold_phase):
    tap,hz=(120,60) if v==132 else (220,50)
    frac=v/tap
    currents=dict.fromkeys(['plate','screen','pre','pa','bias'],0.)
    raw=rectifier_deck(currents,tap,frac,1.,21000,'372JX')
    # The bias tap and heater windings remain coupled to T1 during the disturbance.
    raw='\n'.join(r for r in raw.splitlines() if not r.startswith(('Iplate ','Iscreen ','Ipre ','Ibank ','Igrid ')))+'\n'
    raw=m.replace_card(raw,'Vline',f'Vline line 0 SIN(0 {v*math.sqrt(2)} {hz} 0 0 {cold_phase})')
    raw=m.replace_card(raw,'Rheater','Rheater heater 0 1G')
    raw=raw.replace('Et p_tap 0 core','Et p_tap htct core').replace('Eb p_low 0 core','Eb p_low htct core')
    for ref,node in [('D4','da'),('D6','db')]:
        raw=m.replace_card(raw,ref,f'{ref} {node} charge hvrect')
    raw=raw.replace('Rprimary line core ','Rprimary feed_ac core ')
    cmd='PWL(0 0 7 0 7.00001 1 8.5 1 8.5001 0 8.8 0 8.8001 1 9.4 1 9.4001 0 9.7 0 9.7001 1 10.3 1 10.3001 0)'
    raw=m.bank.configure(raw,series=False,factor=1,leakage=True,selector=tap,corner=-1,
                         heater_fraction=1.,cmd=cmd,load=96900,front=76950)
    raw=m.reference_loads(raw)
    # Replace the old 12 mF pair with the newer 47 mF heater circuit.
    trial,watts,_=trench_start.deck(tap,frac,cold_phase,'stress',.68,.7,'normal',15,75,False,1.05)
    assert abs(watts-10.4434)<.0001
    heater=trial[trial.index('Efil '):trial.index('.end\n')].replace('Sbypass ','Shbypass ')
    heater=heater.replace('PULSE(0 1 0.7 .00001 .00001 1 3)','PWL(0 0 .700 0 .70001 1)')
    assert 'PULSE(' not in heater
    raw=raw[:raw.index('Efil ')]+heater+raw[raw.index('Rcan_leak '):]
    # Keep the B1 high-side divider and both monitor loads. The pass device is a one-way model.
    raw=m.replace_card(raw,'Bfallback','Bfallback screen 0 I=max(0,V(screen)-10)/78400')
    raw=m.replace_card(raw,'R17','R17 pre early 10k')
    raw=m.replace_card(raw,'R501')
    raw=m.replace_card(raw,'R502')
    for k,esr in [(29,.05),(30,.5)]:
        raw=m.replace_card(raw,f'C{k}',f'Rcan{k} main x{k} {esr}',f'Vcan{k} x{k} can{k} 0',f'C{k} can{k} 0 56u')
    # Warm output heaters, 20 mΩ leads and a high-line ballast kept in circuit.
    raw=m.replace_card(raw,'Rheater',f'Rheater heater 0 {6.3/3.1815+.020+.220}')
    # A soft undervoltage cutoff bounds converter drain when the line opens.
    assert raw.count('/max(7,V(port))')==1
    raw=raw.replace('/max(7,V(port))','*min(1,max(0,V(port)-8))/max(7,V(port))')
    return raw,hz


def build(v,phase=90):
    assert v in LINES
    deck,hz=source(v,phase)
    extra=['Rct htct 0 .1','Vguard screen guard_anode 0','D510 guard_anode main DI_US1M',
           'D511 guard_anode main DI_US1M',m.bank.read_model(CACHE/'us1m')]
    for arm,ids in [('a',[501,544,545,502]),('b',[546,547,548,549])]:
        nodes=['main']+[f'bleed_{arm}{k}' for k in (1,2,3)]+['0']
        for i,r in enumerate(ids):extra.append(f'R{r} {nodes[i]} {nodes[i+1]} 220k')
    # BIAS_START is inactive. The three negative-bias steering junctions use a generic diode.
    extra+=['R440 bias_out 0 2.2meg','R441 bias_out bias_store 100k','C440 bias_store 0 10u',
            'D440 bias_out bias hvrect','D441 bias_out dual hvrect','D442 dual bias_start hvrect',
            'Rinactive bias_start 0 1T','Rstartup charge main 680','Rstage mid_stage main 180',
            'Sstage charge mid_stage st0 0 bypass_model','Sbypass charge main command 0 bypass_model',
            '.model bypass_model SW(Ron=.5 Roff=1e10 Vt=.5 Vh=.05)',
            'Sprimary line feed_ac live 0 primary_switch','.model primary_switch SW(Ron=.001 Roff=1G Vt=.5 Vh=.05)']
    # One continuous trajectory. Energize at the crest. Remove and restore loads before each interruption.
    request='PWL(0 1 9.4 1 9.4001 0 9.6 0 9.6001 1 10.3 1 10.3001 0)'
    end=' 10.3 1 10.3001 0'
    extra+=['Vprimary live 0 '+request,
            f'Vstage st0 0 PWL(0 0 1.506 0 1.5061 1{end})',
            f'Vallow command 0 PWL(0 0 3.006 0 3.0061 1{end})']
    # Bounded DC load test. No claim to reproduce individual audio or tube conduction cycles.
    run='PWL(0 0 7.3 0 7.4 1 8.5 1 8.5001 0 8.9 0 9 1 9.4 1 9.4001 0 9.8 0 9.9 1 10.3 1 10.3001 0)'
    extra+=['Vrun run 0 '+run,'Bplate main 0 I=.110*V(run)*min(1,max(0,V(main)/100))',
            'BscreenLoad screenreg 0 I=.020*V(run)*min(1,max(0,V(screenreg)/100))',
            'BpreLoad pre 0 I=.0044*V(run)*min(1,max(0,V(pre)/100))',
            'BearlyLoad early 0 I=.003*V(run)*min(1,max(0,V(early)/100))']
    deck=deck.replace('.end\n','\n'.join(extra)+'\n.end\n')
    assert deck.count('Rct ')==1 and deck.count('Efil ')==1 and deck.count('D510 ')==1
    return deck,hz
