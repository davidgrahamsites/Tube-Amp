"""Draw the lower capacitor voltage directly from the CB-480 refined traces."""
import json
from pathlib import Path

import matplotlib.pyplot as plt

sim = Path(__file__).resolve().parents[1]/'simulation'
data = json.loads((sim/'reservoir-screen-drains.json').read_text())['direct']
plt.rcParams['svg.hashsalt']='renegade-reservoir-drains'
fig,ax=plt.subplots(1,2,figsize=(10,4.0),layout='constrained')
styles=[('lower full','Regulator and guard','#9d3b25'),('lower guard open','Guard disconnected','#286379'),
        ('lower both 18k','Both 18 kΩ contacts closed','#166249'),('lower reverse diodes','US1M across each capacitor','#825592')]
for k,name,color in styles:
    t=data[k][-1]['trace'];a=ax[0 if k in ('lower full','lower guard open') else 1]
    a.plot(t['time_s'],t['lower'],color=color,lw=2,label=name)
for a in ax:
    a.set_xlabel('Seconds after isolation');a.axhline(0,color='#151b20',lw=.9)
    a.grid(alpha=.2);a.legend(loc='upper right',fontsize=8)
ax[0].set(title='C30 with the original bleeders',ylabel='C30 terminal voltage (V)',xlim=(0,30),ylim=(-75,200))
ax[1].set(title='C30 near zero with protection trials',ylabel='C30 terminal voltage (V)',xlim=(3,30),ylim=(-4,6))
fig.savefig(sim/'reservoir-screen-drains.svg',metadata={'Date':None})
