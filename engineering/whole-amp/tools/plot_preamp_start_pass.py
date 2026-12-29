"""Draw the preamp charge and transformer-trip values from the CB-482 receipt."""
import json
from pathlib import Path
import matplotlib.pyplot as plt

sim=Path(__file__).resolve().parents[1]/'simulation'
data=json.loads((sim/'preamp-start-pass.json').read_text())
rows={r['name']:r for r in data['runs']}
fig,(left,right)=plt.subplots(1,2,figsize=(10,4),layout='constrained')
colors=['#186b65','#904423']
for name,color in zip(('132 V to regulation','198 V to regulation'),colors):
    m=rows[name]['pass'];samples=m['samples']
    left.plot([0]+[p['after_request_s'] for p in samples],[m.get('before_cutoff_closure',m.get('before_opening'))['preamp_V']]+[p['preamp_V'] for p in samples],'-o',ms=3,label=name.split(' to')[0],color=color)
    left.plot(m['first_at_95pct_programmed_s'],.95*267.11,'x',ms=8,color=color)
left.axhline(267.11,color='#637783',linestyle=':',lw=1)
left.set(title='Voltage across the preamp reservoir',xlabel='Seconds after the cutoff command',ylabel='Preamp voltage (V)',xlim=(-.05,3.1),ylim=(-5,287))
left.grid(alpha=.2);left.legend()
for i,(label,w) in enumerate([('Ideal ceiling · 132 V',data['published_ideal_control']),('Two devices · 132 V',rows['132 V to regulation']['winding']),('Two devices · 198 V',rows['198 V to regulation']['winding'])]):
    low=min(c['low']['peak_A'] for c in w['monitor_cases'])*1000
    high=max(c['high']['peak_A'] for c in w['monitor_cases'])*1000
    right.plot([low,high],[i,i],color='#8f3e27' if i==0 else '#186b65',lw=8,solid_capstyle='round')
    right.text(high+8,i,f'{low:.0f}–{high:.0f}',va='center',fontsize=9)
right.axvline(450,color='#282f30',linestyle='--',lw=1.3);right.text(454,2.2,'450 mA trip',fontsize=9)
right.set(title='Highest one-cycle winding indication',xlabel='One-cycle RMS, split by winding half (mA)',yticks=[0,1,2],yticklabels=['Ideal · 132 V','Tracked · 132 V','Tracked · 198 V'],ylim=(2.45,-.5),xlim=(210,700))
right.grid(axis='x',alpha=.2)
plt.rcParams['svg.hashsalt']='renegade-preamp-pass-start';fig.savefig(sim/'preamp-start-pass.svg',metadata={'Date':None})
