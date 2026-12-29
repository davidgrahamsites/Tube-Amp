"""Specify stationary copper inputs. Distinguish direct series paths, split loads and probes."""
from functools import lru_cache
from positions import geometry


@lru_cache(maxsize=3)
def pins(tag):
    rows={}
    for k,v in geometry(tag).items():
        for pole,n,*_ in v['pads']:
            if n:rows.setdefault(n,set()).add(k+'.'+pole)
    return rows


def split(s,fault=None):
    a=lambda k:s.lands[k]['A']
    b=lambda k:s.cards[k]['rms_A']
    p=lambda ref:s.lands[ref]['inputs']['pole_A']
    load=s.drive['out_A']
    iq=s.drive['ground_A']
    f=load['U5']+iq['U5']
    u=load['U4']+iq['U4']
    stuck=fault['current_A'] if fault else 0.
    coil=a('K3')
    feed=f if not fault else stuck
    mode=load['U5']-a('R215')
    assert mode>0
    # Allocate the unlocated logic load to five pins equally for the power plane shape test.
    # Treat each load group as aligned. The two rectifier legs are separately resolved.
    oa=[a(k) for k in ('U900','U901')]
    ob=[a(k) for k in ('U10','U11','U12','U630','U631')]
    left,right=a('R508'),a('R512')
    other=load['U4']-f-3*coil-a('U211')
    assert other>0
    c=b('RTANK')
    power={'B_RECT':[b('D4'),b('D6')],
           'B_RAW':[b('C29'),b('C30'),a('R501'),a('R546')],
           'B_SCREEN':[b('C26'),p('J1110')[0],p('J1111')[0]],
           'B_PRE':[p('J1105')[1],a('R17'),b('C25'),b('C13'),3*a('R520'),3*a('R532')],
           'B_EARLY':[p('J1105')[0],b('C12')],
           'BIAS_FILTER':[b('C27'),a('R38')],
           'BIAS_RAW':[b('C28'),a('R39')],
           'BIAS_ADJ':[a('RV10'),a('D440')],
           'BIAS_OUT':[p('J1104')[1],a('R440'),a('R441')],
           'PRE_HEAT_A':[left,right],
           'PRE_HEAT_B':[a('R509'),a('R513')],
           'HREF':[a('R511'),-a('R514'),a('R515')],
           'CTRL_RAW':[u,load['U6']+iq['U6']-35.e-6,35.e-6],
           'U4_SAFE':[u,a('R242')],
           '+12V':[3*coil,feed,other,a('U211')],
           'U5_FILTERED_IN':[0.,stuck] if fault else [f,0.],
           'BRK_OUT':[feed],
           '+5V':[0.]*6 if fault else [mode/5]*5+[a('R215')]}
    return {'power':power,
            'main':{'+12V':[coil]*2,'COIL_CH':[coil]*2,'+15V':oa,'-15V':oa,
                    'B_EARLY':[a(k) for k in ['R4','R7','R12','R15']],
                    'B_PRE':[a(k) for k in ['R21','R22','R29','R30']],
                    'BIAS_OUT':[a('R33'),a('R34')]},
            'reverb':{'+12V':[coil],'+15V':ob,'-15V':ob,
                      'DRIVE_REF':[c*.5,c*.5,0.],'DRIVER':[b('R604'),b('R605')]}}


def series(s,fault=None):
    a=lambda k:s.lands[k]['A']
    b=lambda k:s.cards[k]['rms_A']
    raw=s.drive['out_A']
    g=s.drive['ground_A']
    k=raw['U5'] if not fault else 0.
    before=raw['U5']+g['U5'] if not fault else fault['current_A']
    return {'main':{'GRID_A_FEED':b('C23'),'GRID_B_FEED':b('C24')},
        'power':{
          '+15V':raw['U6'],'-15V':raw['U7'],'NEG_RAW':raw['U7']+g['U7'],
          'U4_FILTERED_IN':raw['U4']+g['U4'],'U4_FEED_MID':raw['U4']+g['U4'],
          'U5_FEED_MID':before,'U5_DAMP':k,'U5_OUT':k,'U5_LOCAL':0.,
          'COIL_REV':a('K3'),'COIL_CH':2*a('K1'),
          'BIAS_AC':a('D7'),'BIAS_DIODE_AC':a('D7'),'BIAS_MIN':a('R503'),
          'BIAS_DUAL':a('D441'),'BIAS_START':a('D442'),'BIAS_STORE':a('R441'),
          'HV_A':a('D3'),'HV_B':a('D5'),'HV_MID_A':a('D4'),'HV_MID_B':a('D6'),
          'MID_A1':a('R508'),'MID_A2':a('R512'),'MID_B1':a('R509'),'MID_B2':a('R513'),
          'GND':b('Rctsense'),'DUMP_D':before if fault else 0.},
        'reverb':{'TANK_IN':b('RTANK'),'DRIVE_CAP':a('R605'),'PICKUP_REF':b('C604')}}


def singles(s,entries,tag,net,rec):
    if '/' in net:
        which=next(pin.split('.')[0] for pin in [rec['source'],rec['sink']] if pin[0]=='D')
        return s.bridge['diode'][which]['rms_A'],'bridge '+which
    if net in entries[tag]:
        mode='selected return' if net in ('GND','PICKUP_REF','BIAS_STORE') else 'assigned path'
        return entries[tag][net],mode
    assert not rec['allocated'],(tag,net)
    # When only two poles exist, either series resistor or capacitor supplies the full branch current.
    if len(pins(tag)[net])==2 and net not in ('GND','NT630'):
        for pole in (rec['source'],rec['sink']):
            k=pole.split('.')[0]
            q=s.lands[k]
            if k[0] in 'RCD' and not k.startswith('RV') and q['A'] is not None:
                return q['A'],'two poles via '+k
    return None,'sensitivity only'
